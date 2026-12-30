import { test, expect } from "@playwright/test";

test("la dictée vocale ajoute la transcription à la question (SpeechRecognition simulé)", async ({
  page,
}) => {
  await page.addInitScript(() => {
    (window as any).confirm = () => true;

    let last: any = null;
    let onresult: ((event: { results: unknown[][] }) => void) | null = null;
    const results = [[{ transcript: "Quel est le solde du compte ?", isFinal: true }]];

    (window as any).SpeechRecognition = class {
      lang = "";
      continuous = false;
      interimResults = false;
      constructor() {
        last = this;
      }
      start() {}
      stop() {}
      abort() {}
      set onresult(fn: any) {
        onresult = fn;
      }
      get onresult() {
        return onresult;
      }
      set onerror(_: any) {}
      get onerror() {
        return null;
      }
      set onend(_: any) {}
      get onend() {
        return null;
      }
      triggerResult() {
        onresult?.({ results });
      }
    };
    (window as any).__voiceLast = () => last;
  });

  await page.goto("/assistant");

  const input = page.locator('input#assistant-question');
  await input.waitFor({ state: "visible", timeout: 20000 });

  const mic = page.locator('button[title="Dicter la question"]').first();
  await mic.waitFor({ state: "visible", timeout: 15000 });
  await mic.click();

  await page.locator('button[title="Arrêter la dictée"]').first().waitFor({
    state: "visible",
    timeout: 15000,
  });

  await page.evaluate(() => {
    (window as any).__voiceLast()?.triggerResult?.();
  });

  await expect(input).toHaveValue(/Quel est le solde du compte/);
});
