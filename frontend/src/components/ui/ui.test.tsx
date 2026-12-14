import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Modal } from "./Modal";
import { Toggle } from "./Toggle";
import { EmptyState } from "./EmptyState";
import { Pagination } from "./Pagination";
import { I18nProvider } from "@/lib/i18n";

function wrap(children: React.ReactNode) {
  return <I18nProvider>{children}</I18nProvider>;
}

describe("Modal", () => {
  it("renders its title and closes with Escape", () => {
    const onClose = vi.fn();
    render(wrap(<Modal open onClose={onClose} title="Test modal"><p>Body</p></Modal>));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Test modal")).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });

  it("renders nothing when closed", () => {
    render(wrap(<Modal open={false} onClose={() => undefined} title="Hidden"><p>Body</p></Modal>));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

describe("Toggle", () => {
  it("reports its state and toggles", () => {
    const onChange = vi.fn();
    render(<Toggle checked={false} onChange={onChange} label="Reviews" />);
    const toggle = screen.getByRole("switch", { name: "Reviews" });
    expect(toggle).toHaveAttribute("aria-checked", "false");
    fireEvent.click(toggle);
    expect(onChange).toHaveBeenCalledWith(true);
  });
});

describe("EmptyState", () => {
  it("shows title, body and action", () => {
    render(wrap(<EmptyState title="No problems" body="Add one" action={<button>Add</button>} />));
    expect(screen.getByText("No problems")).toBeInTheDocument();
    expect(screen.getByText("Add one")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add" })).toBeInTheDocument();
  });
});

describe("Pagination", () => {
  it("disables previous on the first page and moves next", () => {
    const onChange = vi.fn();
    render(wrap(<Pagination page={1} pageSize={20} count={100} onChange={onChange} />));
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(onChange).toHaveBeenCalledWith(2);
  });
});
