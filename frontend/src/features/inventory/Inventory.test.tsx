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

  it("renders asset-type rows with counts", async () => {
    mockApi.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          name: "Byggestrømstavle 32A",
          category: null,
          category_name: "Strøm",
          manufacturer: "PCE",
          model_number: "",
          description: "",
          unit_count: 6,
          available_count: 4,
          on_loan_count: 1,
          faulty_count: 1,
        },
      ],
    });

    renderWithProviders(<Inventory />);

    await waitFor(() => expect(screen.getByText("Byggestrømstavle 32A")).toBeInTheDocument());
    expect(screen.getByText("Strøm")).toBeInTheDocument();
    // The available count cell.
    expect(screen.getByRole("cell", { name: "4" })).toBeInTheDocument();
  });
});
