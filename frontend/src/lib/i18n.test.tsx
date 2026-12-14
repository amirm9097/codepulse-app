import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { I18nProvider, useI18n } from "./i18n";

function Probe() {
  const { t, language, dir, setLanguage } = useI18n();
  return (
    <div>
      <p data-testid="greeting">{t("auth.welcomeBack")}</p>
      <p data-testid="language">{language}</p>
      <p data-testid="dir">{dir}</p>
      <button onClick={() => setLanguage("fa")}>fa</button>
      <button onClick={() => setLanguage("en")}>en</button>
    </div>
  );
}

describe("I18nProvider", () => {
  it("starts in English and switches to Persian RTL", () => {
    render(<I18nProvider><Probe /></I18nProvider>);
    expect(screen.getByTestId("greeting")).toHaveTextContent("Welcome back");
    fireEvent.click(screen.getByText("fa"));
    expect(screen.getByTestId("greeting")).toHaveTextContent("خوش برگشتی");
    expect(screen.getByTestId("language")).toHaveTextContent("fa");
    expect(screen.getByTestId("dir")).toHaveTextContent("rtl");
    expect(document.documentElement.dir).toBe("rtl");
    expect(document.documentElement.lang).toBe("fa");
    expect(localStorage.getItem("codepulse_language")).toBe("fa");
  });

  it("interpolates variables", () => {
    function Greeting() {
      const { t, setLanguage } = useI18n();
      return (
        <div>
          <p>{t("overview.hello", { name: "Ada" })}</p>
          <button onClick={() => setLanguage("en")}>en</button>
        </div>
      );
    }
    render(<I18nProvider><Greeting /></I18nProvider>);
    fireEvent.click(screen.getByText("en"));
    expect(screen.getByText(/Ada/)).toBeInTheDocument();
  });
});
