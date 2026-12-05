// Empty stand-ins for Node modules, so the dashboard preview bundle can include the video pages (it never records).
const no = () => { throw new Error("not in the browser"); };
export const spawn = no, mkdtemp = no, readFile = no, rm = no, readFileSync = no, tmpdir = () => "", join = (...p: string[]) => p.join("/");
export const createRequire = () => no;
export const chromium = {};
export default {};
