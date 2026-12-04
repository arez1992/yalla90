declare module "*.png" {
  const data: ArrayBuffer;
  export default data;
}
declare module "*.sql" {
  const text: string;
  export default text;
}
