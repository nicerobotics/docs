const directory = '/assets/docs/transmission';
function aluminum(sku: string, teeth: number, family: 'solid-web' | 'pocketed') {
  return {
    label: teeth + 'T',
    sku,
    image: `${directory}/gear/20dp-${teeth}t-aluminum-${family}-hex.webp`,
  };
}

export const solidGears = [
  aluminum('NICE-02-01-001', 20, 'solid-web'),
  aluminum('NICE-02-01-002', 22, 'solid-web'),
  aluminum('NICE-02-01-003', 24, 'solid-web'),
  aluminum('NICE-02-01-004', 26, 'solid-web'),
  aluminum('NICE-02-01-005', 28, 'solid-web'),
  aluminum('NICE-02-01-006', 30, 'solid-web'),
  aluminum('NICE-02-01-007', 32, 'solid-web'),
  aluminum('NICE-02-01-008', 34, 'solid-web'),
  aluminum('NICE-02-01-009', 36, 'solid-web'),
  aluminum('NICE-02-01-010', 38, 'solid-web'),
];

export const pocketedGears = [
  aluminum('NICE-02-01-011', 40, 'pocketed'),
  aluminum('NICE-02-01-012', 42, 'pocketed'),
  aluminum('NICE-02-01-013', 44, 'pocketed'),
  aluminum('NICE-02-01-014', 46, 'pocketed'),
  aluminum('NICE-02-01-015', 48, 'pocketed'),
  aluminum('NICE-02-01-016', 50, 'pocketed'),
  aluminum('NICE-02-01-017', 52, 'pocketed'),
  aluminum('NICE-02-01-018', 54, 'pocketed'),
  aluminum('NICE-02-01-019', 56, 'pocketed'),
  aluminum('NICE-02-01-020', 58, 'pocketed'),
  aluminum('NICE-02-01-021', 60, 'pocketed'),
  aluminum('NICE-02-01-022', 62, 'pocketed'),
  aluminum('NICE-02-01-023', 64, 'pocketed'),
  aluminum('NICE-02-01-024', 66, 'pocketed'),
  aluminum('NICE-02-01-025', 68, 'pocketed'),
  aluminum('NICE-02-01-026', 70, 'pocketed'),
  aluminum('NICE-02-01-027', 72, 'pocketed'),
];

export const steelGears = [
  { label: '12T', sku: 'NICE-02-01-031', image: directory + '/gear/20dp-12t-steel-splinexs.webp' },
  { label: '16T', sku: 'NICE-02-01-029', image: directory + '/gear/20dp-16t-steel-hex.webp' },
  { label: '18T', sku: 'NICE-02-01-030', image: directory + '/gear/20dp-18t-steel-hex.webp' },
];
