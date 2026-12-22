"use client";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { CollaboratorsPanel } from "@/components/cv/cv-collaboration-panels";

export default function CvCollaboratorsPage() {
  return (
    <CvWorkspacePage
      title="Collaborateurs"
      description="Gérez les personnes invitées sur le CV courant."
    >
      {(workspace) => (
        <CollaboratorsPanel key={workspace.resume!.id} resumeId={workspace.resume!.id} />
      )}
    </CvWorkspacePage>
  );
}
