function pulley(teeth: number, bore: 'splinexs' | 'hex') {
  return {
    label: teeth + 'T',
    image: `/assets/docs/transmission/timing-pulley/5m-${teeth}t-${bore}.webp`,
  };
}

export const splineXSPulleys = [12, 15, 18].map(teeth => pulley(teeth, 'splinexs'));
export const hexPulleys = [18, 24, 36].map(teeth => pulley(teeth, 'hex'));
