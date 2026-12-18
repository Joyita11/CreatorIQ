export const PLATFORM_OPTIONS = [
  { key: "youtube", label: "YouTube" },
  { key: "instagram", label: "Instagram" },
  { key: "facebook", label: "Facebook" },
  { key: "linkedin", label: "LinkedIn" },
];

export const PLATFORM_LABELS = Object.fromEntries(
  PLATFORM_OPTIONS.map(({ key, label }) => [key, label]),
);
