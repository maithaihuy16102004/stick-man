/* Fractional path sampling shared by route strokes, heads and moving entities. */
(() => {
  function sample(points, progress, interpolate) {
    if (!points.length) return {head: null, visible: []};
    if (points.length === 1) return {head: points[0], visible: [points[0]]};
    const t = Math.max(0, Math.min(1, Number(progress) || 0));
    const position = t * (points.length - 1);
    const index = Math.min(points.length - 2, Math.floor(position));
    const head = t === 1 ? points[points.length - 1]
      : interpolate(points[index], points[index + 1], position - index);
    return {head, visible: t === 1 ? points : [...points.slice(0, index + 1), head]};
  }
  function sampleAngle(angles, progress) {
    if (!angles.length) return 0;
    if (angles.length === 1) return angles[0];
    const position = Math.max(0, Math.min(1, Number(progress) || 0)) * (angles.length - 1);
    const index = Math.min(angles.length - 2, Math.floor(position));
    const from = angles[index], to = angles[index + 1];
    const delta = ((to - from + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
    return from + delta * (position - index);
  }
  globalThis.VebayRouteMotion = {sample, sampleAngle};
})();
