import { expect, test } from "vitest";
import { PAGES } from "../components/pages";
import { GUIDE } from "./guide";

test("the guide explains every section, in the order of the menu", () => {
  expect(GUIDE.map(({ href, title }) => [href, title])).toEqual(
    PAGES.map(({ href, label }) => [href, label]),
  );
});
