// Tells apart colleges that share a name.
export const collegeLabel = (i) => [i.name, i.district?.name, i.address].filter(Boolean).join(' — ');
