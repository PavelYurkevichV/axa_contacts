import React from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import App from "./App.jsx";

vi.mock("./api.js", () => ({
  uploadContactsCsv: vi.fn(),
  fetchContacts: vi.fn().mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
  }),
}));

describe("App (React)", () => {
  it("renders headings and basic layout", async () => {
    render(<App />);
    expect(
      await screen.findByRole("heading", { name: /contacts csv upload/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByPlaceholderText(/search by name or email/i),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /search/i }),
    ).toBeInTheDocument();
  });
});


