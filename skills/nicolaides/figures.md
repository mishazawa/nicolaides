# A person: the `figure` subject

Give the skeleton, and the engine builds the body around it: two arms and two legs of the right length, hands with four fingers and a thumb,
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

## Joints from a photo

`nicolaides joints photo.jpg --scale 0.5` prints a `figure` subject with the joints a pose
detector (MediaPipe) found, in canvas px (`--scale` = canvas px per photo px). It is an
optional tool: if it is not installed it says how, and you can always place joints by eye.
Use its output as a first guess and **look at the render**: the detector reports a
confidence, and it is not proof. A hidden hand, crossed legs, a cropped figure or a second
person often give a joint that is wrong with confidence 0.9. Joints it is unsure of come
commented out, so the engine places them; fix or delete any joint that puts a limb where
the photo does not have one.

## What a figure cannot do

Draw these as a `drawing` with your own routes, following [by-hand.md](by-hand.md):

- a close-up of a hand or a face;
- a pose where one body part wraps around another (a hug, clasped hands, an arm behind the
  head and in front of the hair);
- a child's or a cartoon's proportions;
- a costume that replaces the body's outline (a coat, a long dress), unless `cover` routes
  on the figure are enough.
