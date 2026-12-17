import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import HomePage from "./page";
import { I18nProvider } from "@/lib/i18n";
import { ThemeProvider } from "@/lib/theme";

vi.mock("@/components/shell/LanguageSwitcher", () => ({ LanguageSwitcher: () => null }));

function renderHome() {
  return render(
    <ThemeProvider>
      <I18nProvider>
        <HomePage />
      </I18nProvider>
    </ThemeProvider>,
  );
}

describe("HomePage header", () => {
  it("hides the wordmark and sign-in link on small screens instead of overflowing", () => {
    renderHome();
    const brand = screen.getByRole("link", { name: "CODEPULSE" });
    const wordmark = brand.querySelector("span.hidden");
    expect(wordmark).not.toBeNull();
    expect(wordmark).toHaveClass("sm:inline");
    const signIn = screen.getByRole("link", { name: "Sign in" });
    expect(signIn.parentElement).toHaveClass("hidden", "sm:block");
  });
});
