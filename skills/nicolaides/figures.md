# People and animals: joints first

A figure drawn outline-first gets legs without knees and arms of two lengths. Place the
joints first, as numbers in a comment at the top of the scene, then put the contours around
them. Two complete examples made this way, to copy and change:

- [person.toml](person.toml): standing, front view;
- [seated.toml](seated.toml): seated, side view, holding a book, with a chair and a cat
  (overlap, white-out, objects).

## 1. Choose the head size

One **head** (crown to chin) is the unit. A standing adult is 7.5 heads tall. Choose the
head so that a hand, across the palm (0.4 heads), is at least four times the style's
narrowest fingertip (S; see the styles table in SKILL.md). On a 700 × 990 canvas a 100 px head gives a full figure. If the
figure must be smaller, draw fewer details, not smaller ones.

## 2. Place the joints

Lengths in heads. A limb may look shorter than this (it points at the viewer), never longer.

| Part | Length | Standing figure, from the crown |
|---|---|---|
| Head | 1 | chin at 1 |
| Shoulders, across | 1.5 | shoulder line at 1.4 |
| Shoulder line to hips | 2.2 | hip joints at 3.7, crotch at 4 |
| Upper arm | 1.35 | elbow at the waist |
| Forearm | 1.15 | wrist at the crotch line |
| Hand | 0.75 | fingertips at mid-thigh |
| Thigh | 1.85 | knee at 5.6 |
| Shin | 1.8 | ankle at 7.3 |
| Foot, long | 1.1 | sole at 7.5 |

Write the joints down, then check before drawing anything:

- both upper arms the same length, both forearms, both thighs, both shins;
- both soles on the ground line, unless a foot is lifted;
- elbows bend only one way and knees only the other.

## 3. Put contours around the joints

- A limb is two edges, one on each side of the bone. Draw the outer edge down and the inner
  edge back up, as two routes.
- A limb is widest just below its upper joint and **narrows towards the next joint**. Put one
  landmark of each edge at the joint itself: that is where the outline changes direction, and
  it is what makes a knee or an elbow readable. Widths: upper arm 0.3, wrist 0.2, thigh 0.5,
  knee 0.33, ankle 0.25 heads.
- Four or five landmarks per edge are enough. More points make a wavy limb in a loose style.
- Clothes follow the same joints: a sleeve or trouser edge is the limb's edge moved outward,
  with a hem line across.

## 4. Hands

Decide by the hand's width across the palm on the canvas, against the style's narrowest
fingertip (S):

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

## 5. Feet and shoes

- A foot is 1.1 heads long and has a flat sole on the ground line. From the front it is
  short and wide, toes turned a little outward; from the side it is a wedge with the heel
  behind the ankle.
- Draw it as one closed `smooth` route that starts and ends at the ankle.
- Both soles sit on the same y unless the pose says otherwise.

## 6. Faces

- Few marks, all with `detail >= 0.7`: brows, an upper lid for each eye, a short nose mark,
  the mouth. Eyes sit halfway down the head, not higher.
- A big eye needs a heavy upper lid that cuts the iris. A whole round iris reads as fright.
- Teeth: short marks on the lower half only. Full lines read as bones.
- On a full figure in a bold style, cut the face down to four or five marks.

## 7. Side view and sitting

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

## 8. Objects and furniture

- An object is its own subject, placed in the back-to-front order by what it covers.
- Give it one closed outline for its main face, then one more plane to show thickness (a
  book: the cover, plus a narrow strip of pages along one edge; a table: the top, plus its
  front edge). A single flat quadrilateral reads as a sheet of paper.
- Add the one or two marks that name the object (a spine and a title line, a cup's handle),
  not texture.
- Things that stand on the floor share the figure's ground line.

## 9. Poses and overlap

- Give the pose one clear idea: the weight on one leg, a lean, a reach. Move the joints,
  then check the lengths again.
- A part in front of another (a crossed leg, an arm across the chest) is its own subject,
  listed after the part it covers, with white-out on. Stop the hidden lines where they go
  behind.
- Folds are short strokes that start from an edge or a joint (elbow, knee, waist). Strokes
  in the middle of a flat area read as noise.
- Leave out about half of the inner lines, and let sleeves and trousers stop before they
  close. A figure with every line drawn looks like a diagram.

## 10. Animals

The same order: joints (spine, shoulder, hip, knee, hock, paw), then contours. A dog or a
cat has its knees and hocks bending in opposite directions on the hind leg. Paws are mittens.
Size against a person: a sitting cat is about 2 heads tall, a sitting large dog about 4.
Draw the animal from the same angle and with as much detail as the person next to it. The
cat in [seated.toml](seated.toml) is a starting point.

## 11. Which `part` to use

`part` hands the route to the style's `[proportions]`, which bend a drawing on purpose (a
bigger head, a shorter body). For a person:

- `part = "head"` for the head and face, `part = "eye"` for the eyes;
- `part = "body"` for everything else, limbs included, so the figure stays in one piece;

In `book-ink`, `dotted-contour`, `dry-brush` and `brush-manga` the proportions are neutral and `part`
changes nothing. In `blind-contour` the head grows, the body shrinks and the whole drawing
bends: that is the style. For a straighter figure there, put `"proportions.warp" = 0` in
`[overrides]`.
