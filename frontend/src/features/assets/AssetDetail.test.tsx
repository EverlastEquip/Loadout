import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Routes, Route } from "react-router-dom";
import { renderWithProviders, emptyPage } from "../../test/utils";

vi.mock("../../api/client", async (importActual) => {
  const actual = await importActual<typeof import("../../api/client")>();
  return { ...actual, api: vi.fn() };
});

import { api } from "../../api/client";
import { AssetDetail } from "./AssetDetail";

const mockApi = api as unknown as ReturnType<typeof vi.fn>;

const asset = {
  id: 1,
  asset_tag: "AST-000001",
  asset_type: 2,
  asset_type_name: "Tavle",
  serial_number: "",
  status: "available",
  status_display: "Tilgængelig",
  location: null,
  spot: null,
  container: null,
  purchase_date: null,
  purchase_price: null,
  notes: "",
  effective_location_name: "Værksted",
  supplier: "",
  warranty_until: null,
  custom_values: [],
  images: [],
  attachments: [],
};

function route(path?: string) {
  if (path?.startsWith("/assets/1/history")) return Promise.resolve([]);
  if (path?.startsWith("/assets/1/")) return Promise.resolve(asset);
  if (path?.startsWith("/fault-reports")) return Promise.resolve(emptyPage());
  if (path?.startsWith("/service-records")) return Promise.resolve(emptyPage());
  return Promise.resolve(emptyPage());
}

describe("AssetDetail", () => {
  beforeEach(() => mockApi.mockReset());

  it("submits a fault report through the dialog", async () => {
    mockApi.mockImplementation((path: string, opts?: { method?: string }) => {
      if (opts?.method === "POST") return Promise.resolve({ id: 9 });
      return route(path);
    });

    renderWithProviders(
      <Routes>
        <Route path="/assets/:id" element={<AssetDetail />} />
      </Routes>,
      { route: "/assets/1" },
    );

    await waitFor(() => expect(screen.getByText("AST-000001")).toBeInTheDocument());

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Fejlmeld" }));

    const dialog = screen.getByRole("dialog");
    await user.type(within(dialog).getByLabelText("Beskrivelse"), "Brummer ved belastning");
    await user.click(within(dialog).getByRole("button", { name: "Fejlmeld" }));

    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/assets/1/report-fault/",
        expect.objectContaining({ method: "POST" }),
      ),
    );
  });
});
