import { Circle, Line, Node, NodeProps, Rect } from '@motion-canvas/2d';
import { SimpleSignal, createSignal } from '@motion-canvas/core';
import { CitizenEntity, CrowdTimelineState } from '../contract/ProductionScenePackage';

export interface CrowdFieldProps extends NodeProps {
  citizens: CitizenEntity[];
  timelineStates: CrowdTimelineState[];
  pillarWorldPos?: [number, number, number];
  timeSignal: () => number;
  projector: (worldPos: [number, number, number]) => { x: number; y: number; z: number; scale: number };
}

/**
 * CrowdField: Dynamic Event-Driven Crowd of Munich Citizens for Motion Canvas V4.1.
 *
 * Implements seeded variations in height, costume, hat style, and dynamic convergence
 * toward the Litfaßsäule notice pillar driven by story events.
 */
export class CrowdField extends Node {
  private citizensData: CitizenEntity[];
  private states: CrowdTimelineState[];
  private pillarPos: [number, number, number];
  private timeGetter: () => number;
  private projectWorld: (worldPos: [number, number, number]) => { x: number; y: number; z: number; scale: number };

  public constructor(props: CrowdFieldProps) {
    super(props);
    this.citizensData = props.citizens;
    this.states = props.timelineStates;
    this.pillarPos = props.pillarWorldPos ?? [3.2, 0.0, 1.8];
    this.timeGetter = props.timeSignal;
    this.projectWorld = props.projector;

    this.buildCitizens();
  }

  private buildCitizens() {
    for (const cit of this.citizensData) {
      const citNode = new Node({
        position: () => {
          const t = this.timeGetter();
          const pos = this.getCitizenPosition(cit, t);
          const proj = this.projectWorld(pos);
          return [proj.x, proj.y];
        },
        scale: () => {
          const t = this.timeGetter();
          const pos = this.getCitizenPosition(cit, t);
          const proj = this.projectWorld(pos);
          return proj.scale * (cit.height_px / 180.0);
        },
      });

      // Ground shadow
      citNode.add(
        new Circle({
          x: 0,
          y: 0,
          width: 50,
          height: 12,
          fill: 'rgba(10, 10, 10, 0.40)',
        })
      );

      const h = cit.height_px;
      const legH = h * 0.45;
      const torsoH = h * 0.35;
      const headR = (h * 0.20) / 2;
      const ink = '#151413';

      // Legs
      citNode.add(
        new Line({
          points: [
            [-8, -legH],
            [-10, -legH * 0.5],
            [-9, 0],
          ],
          stroke: ink,
          lineWidth: 3.5,
          lineCap: 'round',
        })
      );
      citNode.add(
        new Line({
          points: [
            [8, -legH],
            [10, -legH * 0.5],
            [11, 0],
          ],
          stroke: ink,
          lineWidth: 3.5,
          lineCap: 'round',
        })
      );

      // Torso / Overcoat
      citNode.add(
        new Line({
          points: [
            [-14, -(legH + torsoH)],
            [14, -(legH + torsoH)],
            [16, -legH + 8],
            [-16, -legH + 8],
          ],
          fill: cit.color,
          stroke: ink,
          lineWidth: 2.0,
          closed: true,
        })
      );

      // Arms
      citNode.add(
        new Line({
          points: [
            [-12, -(legH + torsoH - 2)],
            [-18, -(legH + torsoH * 0.5)],
            [-14, -legH],
          ],
          stroke: ink,
          lineWidth: 3.0,
          lineCap: 'round',
        })
      );
      citNode.add(
        new Line({
          points: [
            [12, -(legH + torsoH - 2)],
            [18, -(legH + torsoH * 0.5)],
            [14, -legH],
          ],
          stroke: ink,
          lineWidth: 3.0,
          lineCap: 'round',
        })
      );

      // Head
      const headCenterY = -(legH + torsoH + headR + 2);
      citNode.add(
        new Circle({
          x: 0,
          y: headCenterY,
          width: headR * 2,
          height: headR * 2.2,
          fill: '#E0C2A0',
          stroke: ink,
          lineWidth: 2.2,
        })
      );

      // Hat Style
      if (cit.hat === 'BOWLER') {
        // Bowler hat dome & brim
        citNode.add(
          new Circle({
            x: 0,
            y: headCenterY - headR * 0.6,
            width: headR * 2.1,
            height: headR * 1.5,
            fill: '#1A1A1A',
          })
        );
        citNode.add(
          new Line({
            points: [[-headR * 1.3, headCenterY - headR * 0.1], [headR * 1.3, headCenterY - headR * 0.1]],
            stroke: '#1A1A1A',
            lineWidth: 2.5,
          })
        );
      } else if (cit.hat === 'CAP') {
        // Flat cloth worker cap
        citNode.add(
          new Rect({
            x: 1,
            y: headCenterY - headR * 0.7,
            width: headR * 2.2,
            height: headR * 0.8,
            radius: 3,
            fill: '#34302C',
          })
        );
        citNode.add(
          new Line({
            points: [[0, headCenterY - headR * 0.4], [headR * 1.4, headCenterY - headR * 0.3]],
            stroke: '#1A1A1A',
            lineWidth: 2.5,
          })
        );
      } else if (cit.hat === 'OFFICER' || cit.hat === 'PICKELHAUBE') {
        // Officer peaked / spiked helmet
        citNode.add(
          new Circle({
            x: 0,
            y: headCenterY - headR * 0.7,
            width: headR * 1.9,
            height: headR * 1.4,
            fill: '#242F28',
          })
        );
        citNode.add(
          new Line({
            points: [[0, headCenterY - headR * 1.3], [0, headCenterY - headR * 1.9]],
            stroke: '#D4AF37', // Gold brass spike
            lineWidth: 2.5,
          })
        );
      }

      this.add(citNode);
    }
  }

  private getCitizenPosition(cit: CitizenEntity, t: number): [number, number, number] {
    const px = this.pillarPos[0];
    const pz = this.pillarPos[2];
    let stateIndex = 0;
    for (let index = 0; index < this.states.length; index++) {
      if (this.states[index].t_start <= t) stateIndex = index;
    }
    const current = this.states[stateIndex];
    const previous = this.states[Math.max(0, stateIndex - 1)];
    const positionAtRadius = (radius: number) => {
      const dx = cit.base_x - px;
      const dz = cit.base_z - pz;
      const distance = Math.max(.001, Math.hypot(dx, dz));
      const variation = .82 + ((cit.id.charCodeAt(cit.id.length - 1) || 0) % 7) * .045;
      return [px + dx / distance * radius * variation, pz + dz / distance * radius * variation] as const;
    };
    const from = stateIndex === 0 ? [cit.base_x, cit.base_z] as const : positionAtRadius(previous.cluster_radius);
    const to = current.state === 'PASSING'
      ? [cit.base_x, cit.base_z] as const
      : positionAtRadius(current.cluster_radius);
    const transition = stateIndex === 0 ? 1 : Math.max(0, Math.min(1, (t - current.t_start) / 1.25));
    const eased = transition * transition * (3 - 2 * transition);
    const energy = /SURGING|EXCITED|CHEER/.test(current.state) ? .035 : .012;
    const bob = Math.sin(t * 5.5 + cit.base_x * 1.7) * energy;
    return [from[0] + (to[0] - from[0]) * eased, bob, from[1] + (to[1] - from[1]) * eased];
  }
}
