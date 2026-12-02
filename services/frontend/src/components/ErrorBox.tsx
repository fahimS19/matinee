import type { ReactNode } from "react";
import { describeError } from "../errors";

// Shows an error the user can act on, with the request id to quote so the
// failing request can be found in the service logs.
export function ErrorBox({ error, children }: { error: unknown; children?: ReactNode }) {
  const info = describeError(error);
  return (
    <div className="error" role="alert">
      <p>{info.message}</p>
      {info.requestId && (
        <p className="request-id">
          If this keeps happening, quote this id: <code>{info.requestId}</code>
        </p>
      )}
      {children && <div className="actions">{children}</div>}
    </div>
  );
}
