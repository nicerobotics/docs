function wheel(diameter: number, hardness: number, sku: string) {
  return {
    label: hardness + 'A',
    image: `/assets/docs/wheels/silicone-wheel/${diameter}in-${hardness}a.webp`,
    sku,
  };
}

export const siliconeWheels = {
  2: [wheel(2, 30, 'NICE-07-03-001'), wheel(2, 45, 'NICE-07-03-002'), wheel(2, 60, 'NICE-07-03-003')],
  3: [wheel(3, 30, 'NICE-07-03-004'), wheel(3, 45, 'NICE-07-03-005'), wheel(3, 60, 'NICE-07-03-006')],
  4: [wheel(4, 30, 'NICE-07-03-007'), wheel(4, 45, 'NICE-07-03-008'), wheel(4, 60, 'NICE-07-03-009')],
};
