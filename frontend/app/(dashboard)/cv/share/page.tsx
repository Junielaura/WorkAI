"use client";

import { useState } from "react";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { PublicSharePanel } from "@/components/cv/cv-collaboration-panels";
import { Alert } from "@/components/ui";

export default function CvSharePage() {
  const [notice, setNotice] = useState<string | null>(null);
  return (
    <CvWorkspacePage
      title="Partage public"
      description="Activez ou révoquez le lien public du CV courant."
    >
      {(workspace) => (
        <div className="space-y-4">
          {notice ? <Alert variant="success">{notice}</Alert> : null}
          <PublicSharePanel
            key={workspace.resume!.id}
            resumeId={workspace.resume!.id}
            onNotice={setNotice}
          />
        </div>
      )}
    </CvWorkspacePage>
  );
}
