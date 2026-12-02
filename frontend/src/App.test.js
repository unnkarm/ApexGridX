import React from "react";
import { createRoot } from "react-dom/client";
import { act } from "react-dom/test-utils";
import App from "./App";

let container = null;
let root = null;

beforeEach(() => {
  global.IS_REACT_ACT_ENVIRONMENT = true;
  global.fetch = jest.fn(() =>
    Promise.resolve({
      ok: true,
      json: () => Promise.resolve({}),
    })
  );
  window.scrollTo = jest.fn();
  window.history.pushState({}, "", "/");
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    if (root) root.unmount();
  });
  if (container) container.remove();
  container = null;
  root = null;
  jest.resetAllMocks();
});

test("renders ApexGrid 2026 hero and sign in/register control", async () => {
  await act(async () => {
    root.render(<App />);
  });
  expect(container.textContent).toMatch(/2026 FORMULA 1/i);
  expect(container.textContent).toMatch(/Sign In \/ Register/i);
});

test("renders 404 Not Found page for unknown routes", async () => {
  window.history.pushState({}, "", "/unknown-telemetry-route");
  await act(async () => {
    root.render(<App />);
  });
  expect(container.textContent).toMatch(/Page Not Found/i);
});
