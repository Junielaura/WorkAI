"use client";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { CommentsPanel } from "@/components/cv/comments-panel";
import { buildCommentSectionOptions } from "@/lib/cv-workspace";

export default function CvCommentsPage() {
  return (
    <CvWorkspacePage
      title="Commentaires"
      description="Ajoutez, résolvez ou supprimez des commentaires sur les sections du CV courant."
    >
      {(workspace) => (
        <CommentsPanel
          key={workspace.resume!.id}
          resumeId={workspace.resume!.id}
          sectionOptions={buildCommentSectionOptions(
            workspace.resume!.content,
            workspace.resume!.language,
          )}
        />
      )}
    </CvWorkspacePage>
  );
}
