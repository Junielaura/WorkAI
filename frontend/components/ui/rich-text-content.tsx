import * as React from "react";

import {
  parseRichText,
  type RichTextAlignment,
  type RichTextRun,
} from "@/lib/rich-text";
import { cn } from "@/lib/utils";

const ALIGNMENT_CLASSES: Record<RichTextAlignment, string> = {
  left: "text-left",
  center: "text-center",
  right: "text-right",
  justify: "text-justify",
};

function renderRun(run: RichTextRun, key: number): React.ReactNode {
  const parts = run.text.split("\n").map((line, index, lines) => (
    <React.Fragment key={index}>
      {line}
      {index < lines.length - 1 ? <br /> : null}
    </React.Fragment>
  ));

  let content: React.ReactNode = parts;
  if (run.underline) content = <u>{content}</u>;
  if (run.italic) content = <i>{content}</i>;
  if (run.bold) content = <b>{content}</b>;

  return <React.Fragment key={key}>{content}</React.Fragment>;
}

export interface RichTextContentProps {
  value: string;
  className?: string;
}

export function RichTextContent({ value, className }: RichTextContentProps) {
  const blocks = parseRichText(value);
  if (blocks.length === 0) return null;

  return (
    <div className={cn("rich-text-content", className)}>
      {blocks.map((block, blockIndex) => {
        if (block.type === "paragraph") {
          return (
            <p key={blockIndex} className={ALIGNMENT_CLASSES[block.alignment]}>
              {block.runs.length > 0 ? block.runs.map(renderRun) : <br />}
            </p>
          );
        }

        const ListTag = block.ordered ? "ol" : "ul";
        return (
          <ListTag
            key={blockIndex}
            className={cn(
              "my-1 space-y-0.5 pl-5",
              block.ordered ? "list-decimal" : "list-disc",
              ALIGNMENT_CLASSES[block.alignment],
            )}
          >
            {block.items.map((item, itemIndex) => (
              <li key={itemIndex} className={ALIGNMENT_CLASSES[item.alignment]}>
                {item.runs.length > 0 ? item.runs.map(renderRun) : <br />}
              </li>
            ))}
          </ListTag>
        );
      })}
    </div>
  );
}
