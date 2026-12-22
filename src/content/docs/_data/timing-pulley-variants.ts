function pulley(teeth: number, bore: 'splinexs' | 'hex', sku: string) {
  return {
    sku,
    label: teeth + 'T',
    image: `/assets/docs/transmission/timing-pulley/5m-${teeth}t-${bore}.webp`,
  };
}

export const splineXSPulleys = [
  pulley(12, 'splinexs', 'NICE-02-03-004'),
  pulley(15, 'splinexs', 'NICE-02-03-005'),
  pulley(18, 'splinexs', 'NICE-02-03-006'),
];
export const hexPulleys = [
  pulley(18, 'hex', 'NICE-02-03-001'),
  pulley(24, 'hex', 'NICE-02-03-002'),
  pulley(36, 'hex', 'NICE-02-03-003'),
];
