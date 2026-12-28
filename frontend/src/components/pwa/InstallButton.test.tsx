import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InstallButton } from "./InstallButton";
import { I18nProvider } from "@/lib/i18n";

type TestWindow = Window & {
  CodePulseNative?: unknown;
  __codepulseInstallPrompt?: unknown;
};

function makePromptEvent() {
  const prompt = vi.fn().mockResolvedValue(undefined);
  const event = new Event("beforeinstallprompt", { cancelable: true }) as Event & {
    prompt: () => Promise<void>;
    userChoice: Promise<{ outcome: string }>;
  };
  event.prompt = prompt;
  event.userChoice = Promise.resolve({ outcome: "accepted" });
  return { event, prompt };
}

describe("InstallButton", () => {
  afterEach(() => {
    const host = window as TestWindow;
    delete host.CodePulseNative;
    delete host.__codepulseInstallPrompt;
  });

  it("shows the button after the browser prompt event and calls prompt on click", async () => {
    render(<I18nProvider><InstallButton /></I18nProvider>);
    expect(screen.queryByRole("button", { name: "Install app" })).not.toBeInTheDocument();

    const { event, prompt } = makePromptEvent();
    fireEvent(window, event);

    const button = await screen.findByRole("button", { name: "Install app" });
    fireEvent.click(button);

    await waitFor(() => expect(prompt).toHaveBeenCalledTimes(1));
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Install app" })).not.toBeInTheDocument(),
    );
  });

  it("uses a prompt captured before the component mounted", async () => {
    const { event } = makePromptEvent();
    (window as TestWindow).__codepulseInstallPrompt = event;

    render(<I18nProvider><InstallButton /></I18nProvider>);

    expect(await screen.findByRole("button", { name: "Install app" })).toBeInTheDocument();
    expect((window as TestWindow).__codepulseInstallPrompt).toBeNull();
  });

  it("hides the install button inside the installed apps", async () => {
    (window as TestWindow).CodePulseNative = { platform: "android", version: "1.2.1", invoke: vi.fn() };
    const { event } = makePromptEvent();
    (window as TestWindow).__codepulseInstallPrompt = event;

    render(<I18nProvider><InstallButton /></I18nProvider>);

    await waitFor(() => expect((window as TestWindow).__codepulseInstallPrompt).toBeNull());
    expect(screen.queryByRole("button", { name: "Install app" })).not.toBeInTheDocument();
  });
});
