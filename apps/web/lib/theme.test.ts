import { afterEach, expect, test, vi } from "vitest";
import { switchTheme, THEME_SCRIPT } from "./theme";

afterEach(() => vi.unstubAllGlobals());

function open(saved: string | null, systemIsDark: boolean) {
  const root = { dataset: {} as Record<string, string> };
  const run = new Function("localStorage", "matchMedia", "document", THEME_SCRIPT);
  run({ getItem: () => saved }, () => ({ matches: systemIsDark }), { documentElement: root });
  return root.dataset.theme;
}

test("the system decides until the user has chosen", () => {
  expect(open(null, true)).toBe("dark");
  expect(open(null, false)).toBe("light");
  expect(open("light", true)).toBe("light");
  expect(open("dark", false)).toBe("dark");
});

test("switching is saved, and works without storage", () => {
  const setItem = vi.fn();
  vi.stubGlobal("localStorage", { setItem });
  const root = { dataset: { theme: "light" } } as unknown as HTMLElement;
  expect(switchTheme(root)).toBe("dark");
  expect(root.dataset.theme).toBe("dark");
  expect(setItem).toHaveBeenCalledWith("paperlens-theme", "dark");

  setItem.mockImplementation(() => {
    throw new Error("blocked");
  });
  expect(switchTheme(root)).toBe("light");
});
