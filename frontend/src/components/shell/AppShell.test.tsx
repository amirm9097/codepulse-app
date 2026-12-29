import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "./AppShell";
import { MobileSidebar } from "./Sidebar";
import { I18nProvider } from "@/lib/i18n";
import { ThemeProvider, THEME_STORAGE_KEY } from "@/lib/theme";

type ShellUser = {
  username: string;
  profile: {
    display_name: string;
    preferred_language: string;
    theme: "system" | "light" | "dark";
    avatar_url: string | null;
  };
  stats: { profile_solved: number | null; solved: number };
};

const authState = vi.hoisted(() => ({
  user: {
    username: "qa",
    profile: { display_name: "", preferred_language: "en", theme: "system", avatar_url: null },
    stats: { profile_solved: null, solved: 0 },
  } as ShellUser | null,
}));

function baseUser(theme: "system" | "light" | "dark"): ShellUser {
  return {
    username: "qa",
    profile: { display_name: "", preferred_language: "en", theme, avatar_url: null },
    stats: { profile_solved: null, solved: 0 },
  };
}

vi.mock("next/dynamic", () => ({ default: () => () => null }));
vi.mock("next/navigation", () => ({ usePathname: () => "/dashboard", useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>{children}</a>
  ),
}));
vi.mock("@/lib/auth", () => ({ useAuth: () => authState }));
vi.mock("@/lib/autoSync", () => ({ runAutoSync: () => Promise.resolve() }));
vi.mock("@/lib/modules", () => ({
  useModules: () => ({
    modules: [],
    loading: false,
    isEnabled: (key?: string | null) => key !== "daily",
    getModule: () => undefined,
    defaultRoute: "/dashboard",
    refresh: async () => undefined,
  }),
}));
vi.mock("./Topbar", () => ({ Topbar: () => null }));

function renderShell() {
  return render(
    <ThemeProvider>
      <I18nProvider>
        <AppShell><p>Shell content</p></AppShell>
      </I18nProvider>
    </ThemeProvider>,
  );
}

describe("AppShell theme hydration", () => {
  beforeEach(() => {
    document.documentElement.dataset.theme = "dark";
    authState.user = baseUser("system");
  });

  it("keeps a theme chosen on this device when the profile default is system", async () => {
    localStorage.setItem(THEME_STORAGE_KEY, "light");
    renderShell();
    expect(await screen.findByText("Shell content")).toBeInTheDocument();
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("light"));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
  });

  it("applies the profile theme when this device has no saved choice", async () => {
    authState.user = baseUser("light");
    renderShell();
    expect(await screen.findByText("Shell content")).toBeInTheDocument();
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("light"));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
  });
});

describe("MobileSidebar", () => {
  it("renders the navigation above the dismiss overlay", () => {
    authState.user = baseUser("system");
    const { container } = render(
      <I18nProvider>
        <MobileSidebar open onClose={() => undefined} />
      </I18nProvider>,
    );
    const drawer = container.querySelector("aside.mobile-nav");
    expect(drawer).not.toBeNull();
    expect(drawer).toHaveClass("z-50");
    expect(container.querySelector(".overlay")).not.toBeNull();
    expect(drawer?.querySelector("a[href='/problems']")).not.toBeNull();
  });

  it("keeps a disabled section in the sidebar but makes it unclickable", () => {
    authState.user = baseUser("system");
    const { container } = render(
      <I18nProvider>
        <MobileSidebar open onClose={() => undefined} />
      </I18nProvider>,
    );
    const drawer = container.querySelector("aside.mobile-nav");
    expect(drawer?.querySelector("a[href='/daily']")).toBeNull();
    const disabled = drawer?.querySelector("[data-disabled-module='daily']");
    expect(disabled).not.toBeNull();
    expect(disabled).toHaveAttribute("aria-disabled", "true");
    expect(disabled).toHaveTextContent("Daily practice");
  });

  it("shows the Codeforces profile solved total when the user set it", () => {
    authState.user = {
      ...baseUser("system"),
      stats: { profile_solved: 535, solved: 527 },
    };
    render(
      <I18nProvider>
        <MobileSidebar open onClose={() => undefined} />
      </I18nProvider>,
    );
    expect(screen.getByText("535 problems solved")).toBeInTheDocument();
    expect(screen.queryByText("527 problems solved")).toBeNull();
  });

  it("shows the synced solved count when no profile total is set", () => {
    authState.user = {
      ...baseUser("system"),
      stats: { profile_solved: null, solved: 527 },
    };
    render(
      <I18nProvider>
        <MobileSidebar open onClose={() => undefined} />
      </I18nProvider>,
    );
    expect(screen.getByText("527 problems solved")).toBeInTheDocument();
  });
});
