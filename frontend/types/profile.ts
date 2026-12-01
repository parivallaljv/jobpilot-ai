export interface Experience { company: string; title: string; start: string; end: string; highlights: string[] }
export interface Education { institution: string; degree: string; year: string }
export interface Project { name: string; description: string; skills: string[] }
export interface ProfileData {
  name: string; summary: string; skills: string[]; experience_years: number;
  experience: Experience[]; education: Education[]; projects: Project[];
}
export interface Preferences {
  preferred_roles: string[]; preferred_locations: string[]; work_modes: string[]; min_salary: number | null;
}
export interface Profile { data: ProfileData; preferences: Preferences; version: number; has_resume: boolean }
