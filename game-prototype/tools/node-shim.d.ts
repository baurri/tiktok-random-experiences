// The Node file functions the terminal tools use (the project has no @types/node).
declare module 'node:fs' {
  export function writeFileSync(path: string | URL, data: string): void;
  export function mkdirSync(path: string | URL, opts?: { recursive?: boolean }): void;
  export function readFileSync(path: string | URL, encoding: 'utf8' | 'latin1'): string;
  export function readdirSync(path: string | URL): string[];
  export function existsSync(path: string | URL): boolean;
  export function statSync(path: string | URL): { isDirectory(): boolean };
  export function rmSync(path: string | URL, opts?: { recursive?: boolean; force?: boolean }): void;
  export function cpSync(src: string | URL, dest: string | URL, opts?: { recursive?: boolean }): void;
}
