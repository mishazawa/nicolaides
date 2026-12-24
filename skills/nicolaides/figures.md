# People and animals

## A person is a `figure` subject

Do not draw a person as raw routes. Give the skeleton, and the engine builds the body
around it: two arms and two legs of the right length, hands with four fingers and a thumb,
a head that looks the right way, and no line drawn through a part that hides it.
[figure.toml](figure.toml) is the example to copy: one figure from joints, one from a named
pose. The full key reference is `nicolaides scene-format`, section `figure`.

1. **Head size.** `head_px` is one head, crown to chin. A standing adult is 7.5 heads, so
   on a 700 × 990 canvas 100 px gives a full figure. The hands get as much detail as the
   style can draw at that size (a mitten, then lines between fingers, then fingers); a
   render warns when the head is too small for the style. For a smaller figure nothing
   else is needed: the engine draws fewer details, not smaller ones.
2. **The pose.** Either
   - `pose = "stand" | "walk" | "sit" | "sit_crossed" | "lie"` and `at = [x, y]` (the
     hips): the engine's mannequin, with correct overlap from every side. Start here when
     one fits; or
   - `joints = {...}`: you place them. Required: `L_sh`, `R_sh`, `L_hip`, `R_hip` and at
     least one of `nose`, `L_ear`, `R_ear`. Add only the joints the pose moves (`R_el`,
     `R_wr` for a raised arm; `L_kn`, `L_an` for a bent leg): the rest hang or stand
     straight by themselves.
3. **Placing joints by hand.** `L_` and `R_` are the person's own: facing you, their left
   is on your right. Write the shoulders first, the hips 2.2 heads below, then the limbs
   by length: upper arm 1.35, forearm 1.15, thigh 1.85, shin 1.8 heads (the numbers the
   engine uses are in `src/nicolaides/figure_skeleton.py`). A limb may look shorter (it
   points at the viewer), never longer: `check` warns about a bone that is too long.
   Elbows bend only one way and knees only the other.
4. **The view** follows from the joints. Front: nose between the ears, shoulders 1.5
   heads apart. Profile: the nose half a head out to one side, both ears at one point,
   both shoulders at one point and both hips at one point. From behind: swap the sides
   (`L_sh` on your left).
5. **What is in front.** The engine decides (far arm behind the body, a raised thigh over
   it). When it is wrong for your pose, give the joints of that limb a depth as a third
   number, in heads: `R_el = [200, 300, -1], R_wr = [250, 330, -1]` is an arm in front of
   the body, `1` behind it.
6. **Hands.** `hands = {left = {curl = 0.9}}` is a fist, `curl = 0` an open hand.
   `shows = "palm"` or `"back"` turns the hand over (the thumb changes side with it);
   `shows = "none"` leaves the hand out, for a hand you draw yourself around a thing.
7. **Clothes, hair, a hat, a thing in the hand** are the figure's own `routes`, in the same
   coordinates, drawn after the body. A closed route named in `cover` hides the body
   behind it (a hat over the hair, a skirt over the legs). A hem is a line across a limb;
   a fold is a short stroke from a joint. `hair = "none"` when you draw the hair yourself.
8. **Render and look.** The structure is right by construction; the pose is only as right
   as your joints. Check the checklist in SKILL.md: does the figure do what was asked, does
   each joint bend the way it can, are the feet on one ground line.

### Joints from a photo

`nicolaides joints photo.jpg --scale 0.5` prints a `figure` subject with the joints a pose
detector (MediaPipe) found, in canvas px (`--scale` = canvas px per photo px). It is an
optional tool: if it is not installed it says how, and you can always place joints by eye.
Use its output as a first guess and **look at the render**: the detector reports a
confidence, and it is not proof. A hidden hand, crossed legs, a cropped figure or a second
person often give a joint that is wrong with confidence 0.9. Joints it is unsure of come
commented out, so the engine places them; fix or delete any joint that puts a limb where
the photo does not have one.

### What a figure cannot do: raw routes

Use a `drawing` with your own routes for a close-up of a hand or a face, a pose where one
body part wraps around another (hugging, hands clasped, an arm behind the head and in
front of the hair), a child's or a cartoon's proportions, a costume that replaces the
body's outline (a coat, a long dress: or give the figure `cover` routes), and animals.
[person.toml](person.toml) (standing, front) and [seated.toml](seated.toml) (side view,
holding a book, a chair and a cat: overlap, white-out, objects) are made that way. The
sections below are for that work.

## 1. Joints first, then contours

Write the joints down as numbers in a comment at the top of the scene, with the bone
lengths above (hand 0.75, foot 1.1 heads), then put the contours around them.

- A limb is two edges, one on each side of the bone. Draw the outer edge down and the inner
  edge back up, as two routes.
- A limb is widest just below its upper joint and **narrows towards the next joint**. Put one
  landmark of each edge at the joint itself: that is where the outline changes direction, and
  it is what makes a knee or an elbow readable. Widths: upper arm 0.3, wrist 0.2, thigh 0.5,
  knee 0.33, ankle 0.25 heads.
- Four or five landmarks per edge are enough. More points make a wavy limb in a loose style.

## 2. Hands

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

## 3. Feet and shoes

- A foot is 1.1 heads long and has a flat sole on the ground line. From the front it is
  short and wide, toes turned a little outward; from the side it is a wedge with the heel
  behind the ankle.
- Draw it as one closed `smooth` route that starts and ends at the ankle.
- Both soles sit on the same y unless the pose says otherwise.

## 4. Faces

- Few marks, all with `detail >= 0.7`: brows, an upper lid for each eye, a short nose mark,
  the mouth. Eyes sit halfway down the head, not higher.
- A big eye needs a heavy upper lid that cuts the iris. A whole round iris reads as fright.
- Teeth: short marks on the lower half only. Full lines read as bones.
- On a full figure in a bold style, cut the face down to four or five marks.

## 5. Side view and sitting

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

## 6. Poses and overlap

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
bigger head, a shorter body). A `figure` sets it by itself. For a person in raw routes:

- `part = "head"` for the head and face, `part = "eye"` for the eyes;
- `part = "body"` for everything else, limbs included, so the figure stays in one piece;

In `book-ink`, `dotted-contour`, `dry-brush` and `brush-manga` the proportions are neutral and `part`
changes nothing. In `blind-contour` the head grows, the body shrinks and the whole drawing
bends: that is the style. For a straighter figure there, put `"proportions.warp" = 0` in
`[overrides]`.
