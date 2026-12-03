import { afterEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ConfirmDialog } from "./ConfirmDialog";
const originalShow = Object.getOwnPropertyDescriptor(
  HTMLDialogElement.prototype,
  "showModal",
);
const originalClose = Object.getOwnPropertyDescriptor(
  HTMLDialogElement.prototype,
  "close",
);
afterEach(() => {
  for (const [name, descriptor] of [
    ["showModal", originalShow],
    ["close", originalClose],
  ] as const) {
    if (descriptor)
      Object.defineProperty(HTMLDialogElement.prototype, name, descriptor);
    else Reflect.deleteProperty(HTMLDialogElement.prototype, name);
  }
});
it("opens a native modal and cancels without confirming submission", () => {
  const show = vi.fn(),
    close = vi.fn(),
    cancel = vi.fn();
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value: show,
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value: close,
  });
  const { unmount } = render(
    <ConfirmDialog title="Submit assessment?" onClose={cancel}>
      <p>Answers will be locked.</p>
    </ConfirmDialog>,
  );
  expect(show).toHaveBeenCalledOnce();
  fireEvent(
    screen.getByText("Submit assessment?").closest("dialog")!,
    new Event("cancel", { cancelable: true }),
  );
  expect(cancel).toHaveBeenCalledOnce();
  unmount();
  expect(close).toHaveBeenCalledOnce();
});
