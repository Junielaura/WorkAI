"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type VoiceState = "idle" | "listening" | "error" | "unsupported";

type SpeechRecognitionLike = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error?: string }) => void) | null;
  onend: (() => void) | null;
};

type SpeechWindow = Window & {
  SpeechRecognition?: new () => SpeechRecognitionLike;
  webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  speechSynthesis?: {
    speak: (utterance: SpeechSynthesisUtterance) => void;
    cancel: () => void;
    readonly speaking: boolean;
    readonly paused: boolean;
  };
};

export function useVoiceInput(
  onTranscript: (text: string) => void,
  { lang: initialLang = "fr-FR" }: { lang?: string } = {},
) {
  const [supported, setSupported] = useState(false);
  const [synthesisSupported, setSynthesisSupported] = useState(false);
  const [state, setState] = useState<VoiceState>("idle");
  const [listening, setListening] = useState(false);
  const [language, setLanguage] = useState(initialLang);
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [speaking, setSpeaking] = useState(false);

  const recognition = useRef<SpeechRecognitionLike | null>(null);
  const listeningRef = useRef(listening);
  listeningRef.current = listening;

  useEffect(() => {
    const speechWindow = window as SpeechWindow;
    setSupported(Boolean(speechWindow.SpeechRecognition || speechWindow.webkitSpeechRecognition));
    setSynthesisSupported(Boolean(speechWindow.speechSynthesis));

    return () => {
      recognition.current?.stop();
      recognition.current?.abort?.();
      recognition.current = null;
      if (typeof window !== "undefined" && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const grantConsent = useCallback(() => {
    setConsent(true);
    setError(null);
  }, []);

  const revokeConsent = useCallback(() => {
    setConsent(false);
    setError(null);
    if (listeningRef.current) {
      recognition.current?.stop();
      recognition.current = null;
      setListening(false);
      setState("idle");
      listeningRef.current = false;
    }
  }, []);

  const toggle = useCallback(() => {
    if (listeningRef.current) {
      recognition.current?.stop();
      setListening(false);
      setState("idle");
      setError(null);
      listeningRef.current = false;
      recognition.current = null;
      return;
    }

    if (!consent) {
      const confirmed = window.confirm(
        "La reconnaissance vocale va accéder au microphone. Acceptez-vous ?",
      );
      if (!confirmed) {
        setError("Le consentement au microphone est requis.");
        return;
      }
      setConsent(true);
    }

    const speechWindow = window as SpeechWindow;
    const Recognition =
      speechWindow.SpeechRecognition || speechWindow.webkitSpeechRecognition;

    if (!Recognition) {
      setState("unsupported");
      setError("La reconnaissance vocale n'est pas supportée dans ce navigateur.");
      return;
    }

    const instance = new Recognition();
    instance.lang = language;
    instance.continuous = false;
    instance.interimResults = false;

    instance.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((result) => result[0]?.transcript ?? "")
        .join(" ")
        .trim();
      if (transcript) {
        onTranscript(transcript);
        setError(null);
      }
    };

    instance.onerror = (event = {}) => {
      const err = event.error || "unknown";
      let message = "Erreur de reconnaissance vocale.";
      if (err === "not-allowed" || err === "permission-denied") {
        message = "Permission du microphone refusée.";
        setConsent(false);
      } else if (err === "no-speech") {
        message = "Aucune parole détectée.";
      } else if (err === "audio-capture") {
        message = "Impossible de capturer l'audio du microphone.";
      } else if (err === "not-allowed") {
        message = "Permission du microphone refusée.";
      }
      setError(message);
      setState("error");
      setListening(false);
      listeningRef.current = false;
      recognition.current = null;
    };

    instance.onend = () => {
      setState("idle");
      setListening(false);
      listeningRef.current = false;
      recognition.current = null;
    };

    recognition.current = instance;
    try {
      instance.start();
      setListening(true);
      listeningRef.current = true;
      setState("listening");
      setError(null);
    } catch {
      setState("error");
      setError("Impossible de démarrer la reconnaissance vocale.");
      recognition.current = null;
    }
  }, [consent, language, onTranscript]);

  const speak = useCallback(
    (text: string) => {
      if (typeof window === "undefined" || !window.speechSynthesis) {
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = language;
      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      window.speechSynthesis.speak(utterance);
    },
    [language],
  );

  const stopSpeaking = useCallback(() => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
    }
  }, []);

  return {
    supported,
    synthesisSupported,
    state,
    listening,
    language,
    setLanguage,
    consent,
    grantConsent,
    revokeConsent,
    error,
    speaking,
    toggle,
    speak,
    stopSpeaking,
  };
}
