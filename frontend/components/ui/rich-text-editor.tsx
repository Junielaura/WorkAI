"use client";

import {
  AlignCenter,
  AlignJustify,
  AlignLeft,
  AlignRight,
  Bold,
  Italic,
  List,
  ListOrdered,
  Underline,
  type LucideIcon,
} from "lucide-react";
import * as React from "react";

import {
  editorHtmlToRichText,
  richTextToEditorHtml,
  richTextToPlainText,
} from "@/lib/rich-text";
import { cn } from "@/lib/utils";

type ActiveState = {
  bold: boolean;
  italic: boolean;
  underline: boolean;
  unorderedList: boolean;
  orderedList: boolean;
  alignLeft: boolean;
  alignCenter: boolean;
  alignRight: boolean;
  alignJustify: boolean;
};

const EMPTY_ACTIVE_STATE: ActiveState = {
  bold: false,
  italic: false,
  underline: false,
  unorderedList: false,
  orderedList: false,
  alignLeft: false,
  alignCenter: false,
  alignRight: false,
  alignJustify: false,
};

type ToolbarAction = {
  key: keyof ActiveState;
  label: string;
  icon: LucideIcon;
  command: string;
};

const TOOLBAR_ACTIONS: ToolbarAction[] = [
  { key: "bold", label: "Gras", icon: Bold, command: "bold" },
  { key: "italic", label: "Italique", icon: Italic, command: "italic" },
  { key: "underline", label: "Souligné", icon: Underline, command: "underline" },
  { key: "unorderedList", label: "Liste à puces", icon: List, command: "insertUnorderedList" },
  {
    key: "orderedList",
    label: "Liste numérotée",
    icon: ListOrdered,
    command: "insertOrderedList",
  },
  { key: "alignLeft", label: "Aligner à gauche", icon: AlignLeft, command: "justifyLeft" },
  { key: "alignCenter", label: "Centrer", icon: AlignCenter, command: "justifyCenter" },
  { key: "alignRight", label: "Aligner à droite", icon: AlignRight, command: "justifyRight" },
  {
    key: "alignJustify",
    label: "Justifier",
    icon: AlignJustify,
    command: "justifyFull",
  },
];

const SELECTION_COMMANDS: Array<[keyof ActiveState, string]> = [
  ["bold", "bold"],
  ["italic", "italic"],
  ["underline", "underline"],
  ["unorderedList", "insertUnorderedList"],
  ["orderedList", "insertOrderedList"],
  ["alignLeft", "justifyLeft"],
  ["alignCenter", "justifyCenter"],
  ["alignRight", "justifyRight"],
  ["alignJustify", "justifyFull"],
];

export interface RichTextEditorProps {
  value: string;
  onChange: (value: string) => void;
  ariaLabel: string;
  placeholder?: string;
  rows?: number;
  disabled?: boolean;
  className?: string;
}

function queryCommandActive(command: string): boolean {
  try {
    return document.queryCommandState(command);
  } catch {
    return false;
  }
}

export function RichTextEditor({
  value,
  onChange,
  ariaLabel,
  placeholder,
  rows = 3,
  disabled = false,
  className,
}: RichTextEditorProps) {
  const editorRef = React.useRef<HTMLDivElement>(null);
  const emittedRef = React.useRef(richTextToEditorHtml(value));
  const suppressInputRef = React.useRef(false);
  const [active, setActive] = React.useState<ActiveState>(EMPTY_ACTIVE_STATE);

  const refreshActive = React.useCallback(() => {
    const editor = editorRef.current;
    const selection = window.getSelection();
    if (!editor || !selection || !editor.contains(selection.anchorNode)) return;

    const next = { ...EMPTY_ACTIVE_STATE };
    for (const [key, command] of SELECTION_COMMANDS) {
      next[key] = queryCommandActive(command);
    }
    setActive(next);
  }, []);

  React.useEffect(() => {
    document.addEventListener("selectionchange", refreshActive);
    return () => document.removeEventListener("selectionchange", refreshActive);
  }, [refreshActive]);

  React.useEffect(() => {
    const editor = editorRef.current;
    if (!editor) return;

    const desired = richTextToEditorHtml(value);
    emittedRef.current = desired;
    const current = editorHtmlToRichText(editor);
    if (current === desired) return;
    if (!desired && !richTextToPlainText(current).trim()) return;

    editor.innerHTML = desired || "<p><br/></p>";
  }, [value]);

  const emitChange = React.useCallback(() => {
    const editor = editorRef.current;
    if (!editor) return;

    const canonical = editorHtmlToRichText(editor);
    const next = richTextToPlainText(canonical).trim() ? canonical : "";
    if (next === emittedRef.current) return;

    emittedRef.current = next;
    onChange(next);
  }, [onChange]);

  const handleInput = () => {
    if (suppressInputRef.current) return;
    emitChange();
  };

  const handlePaste = (event: React.ClipboardEvent<HTMLDivElement>) => {
    event.preventDefault();
    const text = event.clipboardData.getData("text/plain");
    if (!text || disabled) return;

    suppressInputRef.current = true;
    document.execCommand("insertText", false, text);
    suppressInputRef.current = false;
    emitChange();
  };

  const runCommand = (action: ToolbarAction) => {
    const editor = editorRef.current;
    if (!editor || disabled) return;

    const selection = window.getSelection();
    const hasEditorSelection = Boolean(
      selection && selection.rangeCount > 0 && editor.contains(selection.anchorNode),
    );
    if (!hasEditorSelection) {
      editor.focus();
      const range = document.createRange();
      range.selectNodeContents(editor);
      range.collapse(false);
      selection?.removeAllRanges();
      selection?.addRange(range);
    }

    suppressInputRef.current = true;
    document.execCommand(action.command, false);
    suppressInputRef.current = false;
    emitChange();
    refreshActive();
  };

  const empty = !richTextToPlainText(value).trim();

  return (
    <div
      className={cn(
        "overflow-hidden rounded-lg border border-border bg-surface focus-within:border-blue focus-within:ring-1 focus-within:ring-blue",
        disabled && "opacity-60",
        className,
      )}
      data-rich-text-editor={ariaLabel}
    >
      <div
        role="toolbar"
        aria-label={`Mise en forme : ${ariaLabel}`}
        className="flex flex-wrap items-center gap-0.5 border-b border-border bg-background/60 px-1.5 py-1"
      >
        {TOOLBAR_ACTIONS.map((action) => {
          const Icon = action.icon;
          return (
            <button
              key={action.key}
              type="button"
              aria-label={action.label}
              title={action.label}
              aria-pressed={active[action.key]}
              disabled={disabled}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => runCommand(action)}
              className={cn(
                "inline-flex h-7 w-7 items-center justify-center rounded text-muted transition-colors hover:bg-surface hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue disabled:pointer-events-none disabled:opacity-50",
                active[action.key] && "bg-surface text-blue",
              )}
            >
              <Icon aria-hidden="true" className="h-3.5 w-3.5" />
            </button>
          );
        })}
      </div>
      <div className="relative">
        {empty && placeholder ? (
          <span className="pointer-events-none absolute left-3 top-2 text-sm text-muted">
            {placeholder}
          </span>
        ) : null}
        <div
          ref={editorRef}
          role="textbox"
          aria-multiline="true"
          aria-label={ariaLabel}
          aria-placeholder={placeholder}
          contentEditable={!disabled}
          suppressContentEditableWarning
          onInput={handleInput}
          onPaste={handlePaste}
          onKeyUp={refreshActive}
          onMouseUp={refreshActive}
          onFocus={refreshActive}
          onBlur={emitChange}
          className={cn(
            "w-full px-3 py-2 text-sm leading-relaxed text-foreground outline-none [&_ol]:my-1 [&_ol]:list-decimal [&_ol]:pl-5 [&_p]:min-h-[1.25em] [&_ul]:my-1 [&_ul]:list-disc [&_ul]:pl-5 [&_li]:my-0.5",
            disabled && "cursor-not-allowed",
          )}
          style={{ minHeight: `${Math.max(rows, 2) * 1.5}rem` }}
        />
      </div>
    </div>
  );
}
