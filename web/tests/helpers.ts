import AxeBuilder from "@axe-core/playwright";
import { expect, type APIRequestContext, type Page } from "@playwright/test";

export async function get<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(path, { maxRedirects: 0 });
  expect(response.status(), path).toBe(200);
  return response.json();
}

export async function accessible(page: Page, selector?: string) {
  const audit = new AxeBuilder({ page });
  if (selector) audit.include(selector);
  const { violations } = await audit
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map(({ id, nodes }) => ({
    id, count: nodes.length, first: nodes[0].target, reason: nodes[0].failureSummary,
  }))).toEqual([]);
}
