export interface KashidaOptions {
  /** Longest stretch, 1 to 5. Default 3. Lines with data-kashida="match" may use up to 5. */
  max?: number;
}

export interface Kashida {
  /** Lays every element out again. Only needed after changes the script cannot see, such as a new font size. */
  refresh(): void;
  /** Stops watching and puts the page's text back as it was. */
  stop(): void;
}

/** Stretches Urdu text in every element that matches the selector (default "[data-kashida]"), now and later. */
export function kashida(selector?: string, options?: KashidaOptions): Kashida;

/** Places in a word where tatweels may go. */
export function spots(word: string): { at: number; kind: "seen" | "final" | "seen-final" }[];

/** Puts tatweels into a word. */
export function stretch(word: string, at: number, length: number): string;
