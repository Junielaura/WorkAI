"use client";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { HistoryPanel } from "@/components/cv/history-panel";
import { toDraft } from "@/lib/cv-workspace";

export default function CvHistoryPage() {
  return (
    <CvWorkspacePage
      title="Historique des versions"
      description="Créez, restaurez ou supprimez les versions enregistrées du CV courant."
    >
      {(workspace) => (
        <HistoryPanel
          key={workspace.resume!.id}
          resumeId={workspace.resume!.id}
          current={toDraft(workspace.resume!)}
          onRestore={(resume) => {
            workspace.applyResume(resume);
          }}
        />
      )}
    </CvWorkspacePage>
  );
}
