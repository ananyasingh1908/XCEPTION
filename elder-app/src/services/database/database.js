import * as SQLite from 'expo-sqlite';
import { MIGRATIONS } from './migrations';

const DB_NAME = 'fallguardian.db';
let dbInstance = null;
let isInitializing = false;
let initPromise = null;

/**
 * Get or initialize SQLite database instance
 */
export const getDatabase = async () => {
  if (dbInstance) {
    return dbInstance;
  }
  if (isInitializing) {
    return initPromise;
  }
  isInitializing = true;
  initPromise = initDatabase();
  try {
    dbInstance = await initPromise;
    return dbInstance;
  } finally {
    isInitializing = false;
  }
};

/**
 * Initialize SQLite database and run pending migrations
 */
export const initDatabase = async () => {
  try {
    const db = await SQLite.openDatabaseAsync(DB_NAME);

    // Ensure PRAGMA foreign keys and WAL mode for better concurrency
    await db.execAsync(`
      PRAGMA journal_mode = WAL;
      PRAGMA foreign_keys = ON;
    `);

    // Check user_version
    const versionResult = await db.getFirstAsync('PRAGMA user_version');
    const currentVersion = versionResult?.user_version || 0;

    // Apply any migrations where version > currentVersion
    for (const migration of MIGRATIONS) {
      if (migration.version > currentVersion) {
        await migration.up(db);
        await db.execAsync(`PRAGMA user_version = ${migration.version};`);
      }
    }

    dbInstance = db;
    return db;
  } catch (error) {
    console.error('Failed to initialize SQLite database:', error?.message || error);
    throw new Error('Database initialization failed. Local data access may be restricted.');
  }
};

export default {
  getDatabase,
  initDatabase
};
