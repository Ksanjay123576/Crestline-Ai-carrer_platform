// Jobs used to be saved only in this browser. They now live in the
// database through /api/applications/. These two helpers exist only so the
// tracker page can offer to move any older browser-only saves into the
// user's account.

const STORAGE_KEY = "crestline_saved_jobs";

export function getSavedJobs() {
  try {
    const jobs = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return Array.isArray(jobs) ? jobs : [];
  } catch {
    return [];
  }
}

export function clearSavedJobs() {
  localStorage.removeItem(STORAGE_KEY);
}
