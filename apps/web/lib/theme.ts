/** Light or dark. Nothing is saved until the user chooses, so the system decides before that. */

const KEY = "paperlens-theme";

/** Runs in <head> before the first paint, so a dark page never flashes white. */
export const THEME_SCRIPT = `(() => {
  let saved = null;
  try { saved = localStorage.getItem("${KEY}"); } catch {}
  const isDark = saved ? saved === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = isDark ? "dark" : "light";
})()`;

export function switchTheme(root: HTMLElement = document.documentElement): "light" | "dark" {
  const theme = root.dataset.theme === "dark" ? "light" : "dark";
  root.dataset.theme = theme;
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // Some private windows cannot save. The page still changes.
  }
  return theme;
}
