export function canGenerate(role: string): boolean {
  return role !== "viewer";
}

export function canWriteKnowledge(role: string): boolean {
  return role === "operator" || role === "administrator";
}

export function canAudit(role: string): boolean {
  return role === "administrator";
}

export function canAdmin(role: string): boolean {
  return role === "administrator";
}
