import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { renderWithProviders, emptyPage } from "./test/utils";

// Mock the API client; keep the real ApiError class.
vi.mock("./api/client", async (importActual) => {
  const actual = await importActual<typeof import("./api/client")>();
  return { ...actual, api: vi.fn() };
});

import { api, ApiError } from "./api/client";
import { AuthProvider } from "./auth/AuthContext";
import { App } from "./App";

const mockApi = api as unknown as ReturnType<typeof vi.fn>;

describe("auth gate", () => {
  beforeEach(() => mockApi.mockReset());

  it("shows the login screen when unauthenticated", async () => {
    mockApi.mockImplementation((path: string) => {
      if (path === "/auth/me/") return Promise.reject(new ApiError(403, { detail: "x" }));
      return Promise.resolve(emptyPage());
    });

    renderWithProviders(
      <AuthProvider>
        <App />
      </AuthProvider>,
    );

    await waitFor(() => expect(screen.getByRole("button", { name: "Log ind" })).toBeInTheDocument());
  });

  it("shows the app shell when authenticated", async () => {
    mockApi.mockImplementation((path: string) => {
      if (path === "/auth/me/")
        return Promise.resolve({ id: 1, username: "op", is_staff: true });
      return Promise.resolve(emptyPage());
    });

    renderWithProviders(
      <AuthProvider>
        <App />
      </AuthProvider>,
    );

    await waitFor(() => expect(screen.getByRole("link", { name: "Lager" })).toBeInTheDocument());
    // Dashboard loads asynchronously after the shell.
    await waitFor(() => expect(screen.getByText("Overblik")).toBeInTheDocument());
  });
});
