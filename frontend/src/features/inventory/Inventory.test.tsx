import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { renderWithProviders } from "../../test/utils";

vi.mock("../../api/client", async (importActual) => {
  const actual = await importActual<typeof import("../../api/client")>();
  return { ...actual, api: vi.fn() };
});

import { api } from "../../api/client";
import { Inventory } from "./Inventory";

const mockApi = api as unknown as ReturnType<typeof vi.fn>;

describe("Inventory", () => {
  beforeEach(() => mockApi.mockReset());

  it("renders a serialized type row with mode-aware counts", async () => {
    const empty = { count: 0, next: null, previous: null, results: [] };
    const typesPage = {
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          name: "Byggestrømstavle 32A",
          number: null,
          category: null,
          category_name: "Strøm",
          manufacturer: "PCE",
          model_number: "",
          description: "",
          tracking_mode: "serialized",
          quantity_total: 0,
          quantity_available: 0,
          quantity_on_loan: 0,
          location: null,
          spot: null,
          unit_count: 6,
          available_count: 4,
          on_loan_count: 1,
          faulty_count: 1,
        },
      ],
    };
    mockApi.mockImplementation((path?: string) =>
      Promise.resolve(path?.startsWith("/asset-types") ? typesPage : empty),
    );

    renderWithProviders(<Inventory />);

    await waitFor(() => expect(screen.getByText("Byggestrømstavle 32A")).toBeInTheDocument());
    // Serialized types show "available / total enheder".
    expect(screen.getByText("4 / 6 enheder")).toBeInTheDocument();
  });
});
