import type { ResumeContent } from "@/lib/cv-api";

export const SAMPLE_RESUME_CONTENT: ResumeContent = {
  basics: {
    first_name: "Camille",
    last_name: "Martin",
    headline: "Product Manager",
    email: "camille.martin@example.com",
    phone: "+33 6 12 34 56 78",
    address: "12 rue de Rivoli",
    city: "Paris",
    region: "Île-de-France",
    departement: "Paris",
    country: "France",
    linkedin_url: "linkedin.com/in/camille-martin",
    website: "",
    birth_date: null,
    birth_place: "",
    nationality: "Française",
    driving_license: "B",
    marital_status: "",
  },
  summary:
    "Product Manager orientée data avec 6 ans d'expérience. " +
    "J'accompagne des équipes produit de la discovery au lancement, en m'appuyant " +
    "sur la donnée pour prioriser et mesurer l'impact.",
  experiences: [
    {
      title: "Product Manager",
      company: "Acme",
      location: "Paris, France",
      start_date: "2019-09",
      end_date: null,
      current: true,
      description: "",
      achievements: [
        "Piloté la roadmap de la plateforme B2B (+35 % d'activation)",
        "Structuré une équipe produit de 8 personnes",
      ],
    },
    {
      title: "Data Analyst",
      company: "Beta SAS",
      location: "Lyon, France",
      start_date: "2017-01",
      end_date: "2019-08",
      current: false,
      description: "",
      achievements: ["Automatisé le reporting mensuel (gain de 2 jours/mois)"],
    },
  ],
  education: [
    {
      degree: "Master Marketing",
      school: "Université Lyon",
      location: "Lyon, France",
      start_date: "2015-09",
      end_date: "2017-06",
      current: false,
      description: "",
    },
  ],
  skills: [
    { name: "Roadmap", level: 5, category: "Produit" },
    { name: "SQL", level: 4, category: "Data" },
    { name: "Figma", level: 4, category: "Design" },
    { name: "Python", level: 3, category: "Data" },
  ],
  languages: [
    { name: "Français", level: "Langue maternelle" },
    { name: "Anglais", level: "B2" },
  ],
  certifications: [
    { name: "Professional Scrum Product Owner", issuer: "Scrum.org", date: "2021", url: "" },
  ],
  interests: [{ name: "Lecture" }, { name: "Course à pied" }],
  qualities: ["Rigoureuse", "Autonome", "Pédagogue"],
  custom_sections: [],
  section_order: [],
  hidden_sections: [],
};
