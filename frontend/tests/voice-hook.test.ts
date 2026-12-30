import { act } from "react";
import { createRoot } from "react-dom/client";
import * as React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useVoiceInput } from "@/lib/use-voice";

type RecognitionMock = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  start: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
  abort: ReturnType<typeof vi.fn>;
  onresult: ((event: { results: unknown }) => void) | null;
  onerror: ((event: { error?: string }) => void) | null;
  onend: (() => void) | null;
};

function renderHook(
  onTranscript: (text: string) => void,
  options: { lang?: string } = {},
) {
  let current: ReturnType<typeof useVoiceInput> | undefined;
  const snapshot: ReturnType<typeof useVoiceInput> = {} as ReturnType<
    typeof useVoiceInput
  >;
  const TestComp = () => {
    current = useVoiceInput(onTranscript, options);
    Object.assign(snapshot, current);
    return null;
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  act(() => {
    root.render(React.createElement(TestComp));
  });
  return {
    result: snapshot,
    unmount: () => act(() => root.unmount()),
  };
}

const originalConfirm = window.confirm;

beforeEach(() => {
  window.confirm = vi.fn(() => true) as any;
});

afterEach(() => {
  window.confirm = originalConfirm;
  delete (window as any).SpeechRecognition;
  delete (window as any).webkitSpeechRecognition;
  delete (window as any).speechSynthesis;
  delete (window as any).SpeechSynthesisUtterance;
  vi.restoreAllMocks();
});

describe("useVoiceInput", () => {
  it("defaults to French language", () => {
    const { result } = renderHook(vi.fn());
    expect(result.language).toBe("fr-FR");
  });

  it("can be configured with another language", () => {
    const { result } = renderHook(vi.fn(), { lang: "en-US" });
    expect(result.language).toBe("en-US");

    act(() => {
      result.setLanguage("fr-FR");
    });
    expect(result.language).toBe("fr-FR");
  });

  it("reports unsupported when SpeechRecognition is missing", () => {
    delete (window as any).SpeechRecognition;
    delete (window as any).webkitSpeechRecognition;

    const { result } = renderHook(vi.fn());
    expect(result.supported).toBe(false);

    act(() => {
      result.toggle();
    });
    expect(result.state).toBe("unsupported");
    expect(result.listening).toBe(false);
    expect(result.error).toContain("navigateur");
  });

  it("starts listening and reports a transcript", () => {
    const recInstance: RecognitionMock = {
      lang: "",
      continuous: false,
      interimResults: false,
      start: vi.fn(),
      stop: vi.fn(),
      abort: vi.fn(),
      onresult: null,
      onerror: null,
      onend: null,
    };
    (window as any).SpeechRecognition = vi.fn(() => recInstance);

    const onTranscript = vi.fn();
    const { result } = renderHook(onTranscript);

    expect(result.supported).toBe(true);
    expect(result.state).toBe("idle");
    expect(result.listening).toBe(false);

    act(() => {
      result.toggle();
    });

    expect(result.state).toBe("listening");
    expect(result.listening).toBe(true);
    expect(recInstance.start).toHaveBeenCalledTimes(1);
    expect(recInstance.lang).toBe("fr-FR");

    act(() => {
      recInstance.onresult?.({
        results: [[{ transcript: "bonjour", isFinal: true }]],
      });
    });

    expect(onTranscript).toHaveBeenCalledWith("bonjour");
    expect(result.error).toBeNull();

    act(() => {
      recInstance.onend?.();
    });
    expect(result.state).toBe("idle");
    expect(result.listening).toBe(false);
  });

  it("requires explicit consent before starting", () => {
    (window.confirm as any) = vi.fn(() => false);
    delete (window as any).SpeechRecognition;
    (window as any).SpeechRecognition = vi.fn(() => ({
      start: vi.fn(),
      stop: vi.fn(),
      abort: vi.fn(),
      onresult: null,
      onerror: null,
      onend: null,
      lang: "",
      continuous: false,
      interimResults: false,
    }));

    const { result } = renderHook(vi.fn());

    act(() => {
      result.toggle();
    });

    expect(window.confirm).toHaveBeenCalledTimes(1);
    expect(result.consent).toBe(false);
    expect(result.listening).toBe(false);
    expect(result.error).toContain("consentement");
  });

  it("handles permission denied error", () => {
    const recInstance: RecognitionMock = {
      lang: "",
      continuous: false,
      interimResults: false,
      start: vi.fn(),
      stop: vi.fn(),
      abort: vi.fn(),
      onresult: null,
      onerror: null,
      onend: null,
    };
    (window as any).SpeechRecognition = vi.fn(() => recInstance);

    const { result } = renderHook(vi.fn());

    act(() => {
      result.toggle();
    });
    expect(result.state).toBe("listening");

    act(() => {
      recInstance.onerror?.({ error: "not-allowed" });
    });

    expect(result.state).toBe("error");
    expect(result.listening).toBe(false);
    expect(result.consent).toBe(false);
    expect(result.error).toContain("refus");
  });

  it("stops recognition and cancels speech on unmount", () => {
    const recInstance: RecognitionMock = {
      lang: "",
      continuous: false,
      interimResults: false,
      start: vi.fn(),
      stop: vi.fn(),
      abort: vi.fn(),
      onresult: null,
      onerror: null,
      onend: null,
    };
    (window as any).SpeechRecognition = vi.fn(() => recInstance);

    const { result, unmount } = renderHook(vi.fn());
    act(() => {
      result.toggle();
    });
    expect(recInstance.start).toHaveBeenCalledTimes(1);

    unmount();
    expect(recInstance.stop).toHaveBeenCalled();
    expect(recInstance.abort).toHaveBeenCalled();
  });

  it("reads text aloud with speechSynthesis when available", () => {
    const utterances: any[] = [];
    const synth = {
      speak: vi.fn((utt: any) => {
        utterances.push(utt);
        utt.onstart?.();
        utt.onend?.();
      }),
      cancel: vi.fn(),
      get speaking() {
        return false;
      },
      get paused() {
        return false;
      },
    };
    (window as any).speechSynthesis = synth;
    (window as any).SpeechSynthesisUtterance = class {
      lang = "";
      onstart: any;
      onend: any;
      onerror: any;
      constructor(public text: string) {}
    } as any;

    const { result } = renderHook(vi.fn(), { lang: "en-US" });

    act(() => {
      result.speak("Bonjour le monde");
    });

    expect(synth.speak).toHaveBeenCalledTimes(1);
    const utt = utterances[0];
    expect(utt.text).toBe("Bonjour le monde");
    expect(utt.lang).toBe("en-US");
    expect(result.speaking).toBe(false);

    act(() => {
      result.stopSpeaking();
    });
    expect(synth.cancel).toHaveBeenCalled();
  });

  it("speak is a no-op when speechSynthesis is unavailable", () => {
    delete (window as any).speechSynthesis;
    const { result } = renderHook(vi.fn());
    expect(() => {
      act(() => {
        result.speak("test");
      });
    }).not.toThrow();
    expect(result.speaking).toBe(false);
  });
});
