# By hand: people in raw routes, animals, objects

For what the `figure` subject cannot do (see [figures.md](figures.md)) and for everything
that is not a person. Worked examples: [person.toml](person.toml) (standing, front) and
[seated.toml](seated.toml) (side view, a book, a chair, a cat: overlap, white-out, objects).

## Joints first, then contours

Write the joints down as numbers in a comment at the top of the scene, then put the
contours around them. Lengths in heads: a standing adult 7.5, shoulders 1.5 apart, hips 2.2
below them, upper arm 1.35, forearm 1.15, hand 0.75, thigh 1.85, shin 1.8, foot 1.1.

- A limb is two edges, one on each side of the bone. Draw the outer edge down and the inner
  edge back up, as two routes.
- A limb is widest just below its upper joint and **narrows towards the next joint**. Put one
  landmark of each edge at the joint itself: that is where the outline changes direction, and
  it is what makes a knee or an elbow readable. Widths: upper arm 0.3, wrist 0.2, thigh 0.5,
  knee 0.33, ankle 0.25 heads.
- Four or five landmarks per edge are enough. More points make a wavy limb in a loose style.

## Hands

Decide by the hand's width across the palm (0.4 heads) on the canvas, against the style's
narrowest fingertip (S; the styles table in SKILL.md):

| Hand width | Draw |
|---|---|
| under 5 × S | a mitten: one closed `smooth` shape for the back of the hand and the four fingers, a thumb beside it |
| 5 to 12 × S | the mitten and thumb, plus two or three short lines between the fingers |
| over 12 × S (a close-up) | every finger its own subject, listed back to front, each a closed-looking outline with a nail, two short knuckle marks and, in ink styles, a hatched band on the shaded side. Needs white-out (`"occlusion.mode" = "whiteout"`) |

Crooked fingers are fine; a wrong number of them is not. Count the fingers in the PNG:
four and a thumb at most. If the count is off, go one row up in the table.

Give `detail = 1.0` to every hand landmark that is closer than 2 × S to the next one; the
rest of the outline can stay at `0.5`. A fist is the mitten with the thumb across it.

A hand that holds something is its own subject, drawn after that thing. The four fingers
lie across the near side of the object as a mitten with one or two lines between fingers;
the thumb is on the far side and is not drawn, or shows as a short bump at the object's
edge. The wrist lines stop at the mitten.

## Feet and shoes

- A foot is 1.1 heads long and has a flat sole on the ground line. From the front it is
  short and wide, toes turned a little outward; from the side it is a wedge with the heel
  behind the ankle.
- Draw it as one closed `smooth` route that starts and ends at the ankle.
- Both soles sit on the same y unless the pose says otherwise.

## Faces

- Few marks, all with `detail >= 0.7`: brows, an upper lid for each eye, a short nose mark,
  the mouth. Eyes sit halfway down the head, not higher.
- A big eye needs a heavy upper lid that cuts the iris. A whole round iris reads as fright.
- Teeth: short marks on the lower half only. Full lines read as bones.
- On a full figure in a bold style, cut the face down to four or five marks.

## Side view and sitting

- **Head in profile**: one route down the front (forehead, a step in at the eye, the nose
  out, lips as two small steps, chin), then the jaw back up towards the ear. One eye, one
  brow. The head is as deep as it is tall.
- **Torso from the side**: a back line and a front line. Depth in heads: neck 0.45, chest
  0.9, waist 0.75, hips 0.9.
- **Far limbs**: in a side view the far arm and the far leg are hidden or show only a
  piece (a shin, a shoe) a little ahead of or behind the near one. Draw that piece as its
  own subject, before the body. One visible arm is correct, not a missing arm.
- **Sitting**: the seat is at shin height (1.8 heads above the ground). The thigh lies flat
  on it, hip at the back of the seat, knee over the front edge, shin straight down. The
  body's back line touches the chair's back or leans a little off it.
- **Looking at something**: tilt the whole head towards it (rotate its landmarks about the
  neck) and put the thing where the eye line goes.

## Objects and furniture

- An object is its own subject, placed in the back-to-front order by what it covers.
- Give it one closed outline for its main face, then one more plane to show thickness (a
  book: the cover, plus a narrow strip of pages along one edge; a table: the top, plus its
  front edge). A single flat quadrilateral reads as a sheet of paper.
- Add the one or two marks that name the object (a spine and a title line, a cup's handle),
  not texture.
- Things that stand on the floor share the figure's ground line.

## Poses and overlap

- Give the pose one clear idea: the weight on one leg, a lean, a reach. Move the joints,
  then check the lengths again.
- A part in front of another (a crossed leg, an arm across the chest) is its own subject,
  listed after the part it covers, with white-out on. Stop the hidden lines where they go
  behind.
- Folds are short strokes that start from an edge or a joint (elbow, knee, waist). Strokes
  in the middle of a flat area read as noise.
- Leave out about half of the inner lines, and let sleeves and trousers stop before they
  close. A figure with every line drawn looks like a diagram.

## Animals

The same order: joints (spine, shoulder, hip, knee, hock, paw), then contours. A dog or a
cat has its knees and hocks bending in opposite directions on the hind leg. Paws are mittens.
Size against a person: a sitting cat is about 2 heads tall, a sitting large dog about 4.
Draw the animal from the same angle and with as much detail as the person next to it. The
cat in [seated.toml](seated.toml) is a starting point.

## Which `part` to use

`part` hands the route to the style's `[proportions]`, which bend a drawing on purpose (a
bigger head, a shorter body):

- `part = "head"` for the head and face, `part = "eye"` for the eyes;
- `part = "body"` for everything else, limbs included, so the figure stays in one piece.

Only `blind-contour` bends proportions (the head grows, the body shrinks, the whole drawing
swims); elsewhere `part` changes nothing. For a straighter figure there, put
`"proportions.warp" = 0` in `[overrides]`.
