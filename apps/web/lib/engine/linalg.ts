export type Matrix = number[][];
export function zeros(n: number): Matrix {
  return Array.from({ length: n }, () => Array(n).fill(0));
}
export function stiffness(k: number[]): Matrix {
  const a = zeros(k.length);
  k.forEach((v, i) => {
    a[i][i] += v;
    if (i) {
      a[i - 1][i - 1] += v;
      a[i][i - 1] -= v;
      a[i - 1][i] -= v;
    }
  });
  return a;
}
// Symmetric Jacobi eigensolver; ascending eigenvalues of M^-1/2 K M^-1/2.
export function eigenvalues(m: number[], k: number[]): number[] {
  const a = stiffness(k).map((row, i) =>
    row.map((v, j) => v / Math.sqrt(m[i] * m[j])),
  );
  const n = m.length;
  for (let iter = 0; iter < 100 * n * n; iter++) {
    let p = 0,
      q = 0,
      largest = 0;
    for (let i = 0; i < n; i++)
      for (let j = i + 1; j < n; j++)
        if (Math.abs(a[i][j]) > largest) {
          largest = Math.abs(a[i][j]);
          p = i;
          q = j;
        }
    if (largest < 1e-12 * Math.max(1, ...a.map((r, i) => Math.abs(r[i]))))
      break;
    const angle = 0.5 * Math.atan2(2 * a[p][q], a[q][q] - a[p][p]);
    const c = Math.cos(angle),
      s = Math.sin(angle),
      ap = a[p][p],
      aq = a[q][q],
      v = a[p][q];
    for (let i = 0; i < n; i++)
      if (i !== p && i !== q) {
        const x = a[i][p],
          y = a[i][q];
        a[i][p] = a[p][i] = c * x - s * y;
        a[i][q] = a[q][i] = s * x + c * y;
      }
    a[p][p] = c * c * ap - 2 * c * s * v + s * s * aq;
    a[q][q] = s * s * ap + 2 * c * s * v + c * c * aq;
    a[p][q] = a[q][p] = 0;
  }
  return a.map((r, i) => r[i]).sort((a, b) => a - b);
}
export function factor(a: Matrix): (b: number[]) => number[] {
  const n = a.length,
    l = zeros(n);
  for (let i = 0; i < n; i++)
    for (let j = 0; j <= i; j++) {
      let v = a[i][j];
      for (let k = 0; k < j; k++) v -= l[i][k] * l[j][k];
      if (i === j) {
        if (v <= 0) throw new Error("Matrix not positive definite");
        l[i][j] = Math.sqrt(v);
      } else l[i][j] = v / l[j][j];
    }
  return (b) => {
    const x = b.slice();
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < i; j++) x[i] -= l[i][j] * x[j];
      x[i] /= l[i][i];
    }
    for (let i = n - 1; i >= 0; i--) {
      for (let j = i + 1; j < n; j++) x[i] -= l[j][i] * x[j];
      x[i] /= l[i][i];
    }
    return x;
  };
}
