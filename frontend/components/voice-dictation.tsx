"use client"

import { useState, useEffect } from "react"

export function useVoiceDictation({
  onResult,
  onError,
  continuous = false,
}: {
  onResult: (text: string) => void
  onError: (error: string) => void
  continuous?: boolean
}) {
  const [supported, setSupported] = useState(false)
  const [isListening, setIsListening] = useState(false)

  useEffect(() => {
    const SpeechRecognition =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition

    if (SpeechRecognition) {
      setSupported(true)
      const recognition = new SpeechRecognition()
      recognition.continuous = continuous
      recognition.interimResults = false
      recognition.lang = "fr-FR"

      recognition.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript
        onResult(transcript)
      }

      recognition.onerror = (event: any) => {
        onError(event.error)
      }

      return () => {
        recognition.stop()
      }
    } else {
      setSupported(false)
      // Fallback: show a message and optionally use a text input
      onError("Web Speech API non supportée dans ce navigateur")
    }
  }, [onResult, onError, continuous])

  const start = () => {
    if (supported) {
      setIsListening(true)
      ;(window as any).SpeechRecognition?.().start()
    }
  }

  const stop = () => {
    if (supported) {
      setIsListening(false)
      ;(window as any).SpeechRecognition?.stop()
    }
  }

  return { supported, isListening, start, stop }
}
