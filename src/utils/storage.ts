import type { RoomProject } from '../types/studio';
import type { BuilderDraft } from './builderHelpers';
import { SEED_PROJECTS } from '../data/seedProjects';

const DB_NAME = 'framestage-studio-db';
const DB_VERSION = 2;
const STORE_NAME = 'projects';
const BUILDER_STORE = 'builder_draft';
const BUILDER_KEY = 'active-builder-draft';
const ACTIVE_KEY = 'framestage-active-project-id';

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB unavailable'));
      return;
    }
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains(BUILDER_STORE)) {
        db.createObjectStore(BUILDER_STORE, { keyPath: 'id' });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('Failed to open database'));
  });
}

export async function loadProjects(): Promise<RoomProject[]> {
  try {
    const db = await openDB();
    const rows = await new Promise<RoomProject[]>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const store = tx.objectStore(STORE_NAME);
      const req = store.getAll();
      req.onsuccess = () => resolve((req.result as RoomProject[]) ?? []);
      req.onerror = () => reject(req.error);
    });
    db.close();

    if (rows.length > 0) {
      return rows.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
    }

    await saveAllProjects(SEED_PROJECTS);
    return SEED_PROJECTS;
  } catch {
    return SEED_PROJECTS;
  }
}

export async function saveProject(project: RoomProject): Promise<void> {
  try {
    const db = await openDB();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      tx.objectStore(STORE_NAME).put(project);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Gracefully skip persistence if browser storage is restricted
  }
}

export async function saveAllProjects(projects: RoomProject[]): Promise<void> {
  try {
    const db = await openDB();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      const store = tx.objectStore(STORE_NAME);
      for (const project of projects) {
        store.put(project);
      }
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Ignore storage quota errors
  }
}

export async function deleteProjectById(id: string): Promise<void> {
  try {
    const db = await openDB();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      tx.objectStore(STORE_NAME).delete(id);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Ignore
  }
}

export function getActiveProjectId(): string | null {
  try {
    return localStorage.getItem(ACTIVE_KEY);
  } catch {
    return null;
  }
}

export function setActiveProjectId(id: string): void {
  try {
    localStorage.setItem(ACTIVE_KEY, id);
  } catch {
    // Ignore
  }
}

export async function loadBuilderDraft(): Promise<BuilderDraft | null> {
  try {
    const db = await openDB();
    const row = await new Promise<BuilderDraft | undefined>((resolve, reject) => {
      const tx = db.transaction(BUILDER_STORE, 'readonly');
      const req = tx.objectStore(BUILDER_STORE).get(BUILDER_KEY);
      req.onsuccess = () => resolve(req.result as BuilderDraft | undefined);
      req.onerror = () => reject(req.error);
    });
    db.close();
    return row ?? null;
  } catch {
    return null;
  }
}

export async function saveBuilderDraft(draft: BuilderDraft): Promise<void> {
  try {
    const db = await openDB();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(BUILDER_STORE, 'readwrite');
      tx.objectStore(BUILDER_STORE).put({ ...draft, id: BUILDER_KEY });
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Ignore storage restriction errors
  }
}

