// Package events publishes messages to RabbitMQ (ARCHITECTURE.md §2.5, ADR-004).
package events

import (
	"context"
	"errors"
	"sync"
	"time"

	amqp "github.com/rabbitmq/amqp091-go"
)

// Exchange is the topic exchange all Matinee events go to.
const Exchange = "matinee.events"

// Publisher sends persistent messages and waits for RabbitMQ's publisher
// confirm. The outbox relay calls Connect every second, so the exchange exists
// as soon as booking-svc runs and a dropped connection is replaced even when
// nothing is waiting to be sent; after a publish error the connection is
// dropped and the next call connects again. booking-svc declares only the exchange:
// queues belong to their consumers (notification-svc).
type Publisher struct {
	url string

	mu   sync.Mutex // one publish at a time; guards conn and ch
	conn *amqp.Connection
	ch   *amqp.Channel
}

// NewPublisher returns a publisher; nothing is connected yet.
func NewPublisher(url string) *Publisher {
	return &Publisher{url: url}
}

// Connect makes sure there is a live connection (with the exchange declared),
// reconnecting if the old one was closed. It does nothing when connected.
func (p *Publisher) Connect() error {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.ensureConnected()
}

// Publish sends body with the routing key and returns nil only after RabbitMQ
// confirmed it has taken the message.
func (p *Publisher) Publish(ctx context.Context, routingKey, messageID string, body []byte) error {
	p.mu.Lock()
	defer p.mu.Unlock()

	if err := p.ensureConnected(); err != nil {
		return err
	}

	confirm, err := p.ch.PublishWithDeferredConfirmWithContext(ctx, Exchange, routingKey,
		false, // mandatory: no, a message with no bound queue is dropped by the exchange
		false, // immediate: not supported by RabbitMQ
		amqp.Publishing{
			ContentType:  "application/json",
			DeliveryMode: amqp.Persistent, // written to disk by RabbitMQ
			MessageId:    messageID,
			Timestamp:    time.Now().UTC(),
			Body:         body,
		})
	if err != nil {
		p.disconnect()
		return err
	}
	acked, err := confirm.WaitContext(ctx)
	if err != nil {
		p.disconnect() // no answer in time: the connection may be dead
		return err
	}
	if !acked {
		return errors.New("rabbitmq rejected the message (nack)")
	}
	return nil
}

// ensureConnected reconnects if there is no connection or RabbitMQ closed it
// (broker restart, network drop). Caller holds p.mu.
func (p *Publisher) ensureConnected() error {
	if p.conn != nil && !p.conn.IsClosed() && !p.ch.IsClosed() {
		return nil
	}
	p.disconnect()
	return p.connect()
}

// connect opens a connection and a channel in confirm mode and declares the
// exchange (durable topic; declaring is idempotent). Caller holds p.mu.
func (p *Publisher) connect() error {
	conn, err := amqp.DialConfig(p.url, amqp.Config{
		Dial:       amqp.DefaultDial(5 * time.Second),
		Properties: amqp.Table{"connection_name": "booking-svc"}, // shown in the RabbitMQ UI
	})
	if err != nil {
		return err
	}
	ch, err := conn.Channel()
	if err == nil {
		err = ch.ExchangeDeclare(Exchange, "topic", true, false, false, false, nil)
	}
	if err == nil {
		err = ch.Confirm(false)
	}
	if err != nil {
		_ = conn.Close()
		return err
	}
	p.conn, p.ch = conn, ch
	return nil
}

// disconnect closes and forgets the connection. Caller holds p.mu.
func (p *Publisher) disconnect() {
	if p.conn != nil {
		_ = p.conn.Close() // also closes the channel; may fail if already broken
	}
	p.conn, p.ch = nil, nil
}

// Close closes the connection (at shutdown).
func (p *Publisher) Close() {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.disconnect()
}
