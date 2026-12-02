// Turns an error into the message the user reads and what the page should do next.
import { ApiError } from "./api";

export type ErrorAction =
  | "refresh-seats" // someone else took a seat: reload the seat map
  | "back-to-seats" // the hold is gone: pick seats again
  | "try-another-card" // card declined: stay on checkout
  | "login" // session over: log in again
  | "retry" // server or network trouble: try again
  | "none"; // fix the input and resubmit

export type ErrorInfo = { message: string; action: ErrorAction; requestId: string | null };

const TRY_AGAIN = "Something is not working on our side right now. Please try again in a moment.";

export function describeError(error: unknown): ErrorInfo {
  if (!(error instanceof ApiError)) {
    return { message: "Something unexpected went wrong. Please try again.", action: "retry", requestId: null };
  }
  const info = (message: string, action: ErrorAction): ErrorInfo => ({ message, action, requestId: error.requestId });

  switch (error.code) {
    case "SEAT_TAKEN":
      return info("Sorry, one or more of these seats were just taken by someone else. The seat map has been refreshed.", "refresh-seats");
    case "HOLD_EXPIRED":
      return info("Your seat hold has expired (holds last 5 minutes). Please pick your seats again.", "back-to-seats");
    case "PAYMENT_DECLINED":
      return info("Your card was declined. Please try another card.", "try-another-card");
    case "INVALID_CREDENTIALS":
      return info("Wrong email or password.", "none");
    case "EMAIL_TAKEN":
      return info("An account with this email already exists. Log in instead.", "none");
    case "VALIDATION_ERROR":
      return info(`Please check your input: ${error.message}`, "none");
    case "NOT_FOUND":
      return info("We could not find that. It may no longer exist.", "none");
  }
  if (error.status === 401) {
    return info("Your session has ended. Please log in again.", "login");
  }
  if (error.code === "DEPENDENCY_UNAVAILABLE" || error.status === 0 || error.status >= 500) {
    return info(TRY_AGAIN, "retry");
  }
  return info(error.message, "none");
}
