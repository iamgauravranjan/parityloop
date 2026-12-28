/** True when a run was made by the offline stand-in. Older runs saved it as "offline-fake (no Gemini key)". */
export const isOffline = (model?: string | null) => /^offline/i.test(model ?? '')

export const modelLabel = (model: string) => (isOffline(model) ? 'Offline practice mode (not Gemini)' : model)
