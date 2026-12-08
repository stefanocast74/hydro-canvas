# Vibe-Modelling — building an input file by describing it in words

Vibe-modelling is a shortcut for creating a Hydro-Canvas model without filling in
every field by hand. Instead of placing nodes and typing dozens of
properties yourself, you **describe your system in plain language to an
AI assistant** (ChatGPT, Claude, Gemini, or any similar tool), and it
produces a ready-to-open Hydro-Canvas input file for you.

You don't need to know anything about the file format, the property
names, or how the AI does it. You describe the plant; the AI writes the
file; you open it in Hydro-Canvas and refine it.

> **Important — the result is a draft, not a finished model.** The AI
> fills in gaps and makes reasonable guesses. Some of those guesses
> matter a lot (see "What to check afterwards"). Always open the model
> in Hydro-Canvas, review it, and correct it with engineering judgement before
> trusting any result. Vibe-modelling saves you the tedious setup — it
> does not replace your review.

---

## How it works: the bridge file

The whole thing relies on one file that ships with Hydro-Canvas:
**`vibemodelling.md`**. This file is written *for the AI*, not for you —
it tells the assistant exactly how Hydro-Canvas's input files are structured, so
that what it produces actually loads. You never need to read it.

You can find it in the Hydro-Canvas installation folder, under `help/`
(`help/vibemodelling.md`). Keep it handy — you'll hand it to the AI
every time.

> If you skip this file and just ask an AI to "make me a Hydro-Canvas model", it
> will invent a format of its own that Hydro-Canvas cannot open. The
> `vibemodelling.md` file is what makes the output correct. It is the
> bridge — don't leave it out.

---

## The procedure, step by step

1. **Open any AI assistant** that lets you attach or paste a file
   (ChatGPT, Claude, Gemini, etc.).
2. **Give it the bridge file** `vibemodelling.md` — attach it, or paste
   its full contents into the conversation.
3. **Describe your system** in the same message, in plain language. The
   more concrete you are about pipes, levels, and machines, the less the
   AI has to guess (see the prompt examples below).
4. **Let it generate the model.** It will return the input file (in JSON
   form) together with a short report of the assumptions it made and any
   questions it has.
5. **Read the assumptions report.** This is where the AI tells you what
   it invented. Anything flagged as important deserves a second look.
6. **Save the file** (e.g. `my_model.json`) and open it in Hydro-Canvas with
   **Load model**.
7. **Review and refine it in Hydro-Canvas** — check the layout, the properties,
   and especially the critical parameters below, then run it.

That's it. No installation, no configuration, no special AI account —
any capable assistant works, because the bridge file carries all the
Hydro-Canvas-specific knowledge.

---

## Writing a good description: examples

The single most useful habit is: **the more precise your description,
the fewer guesses the AI has to make.** You don't have to give
everything — but whatever you leave out, the AI will fill in on its own.

### A minimal description

> "A pump pushes water from a low reservoir up to a higher reservoir
> through a single pipe, with a check valve on the pump discharge. The
> pump trips after one second."

This works — you'll get a valid model — but the AI will have to assume
pipe lengths, diameters, wave speeds, pump ratings, inertia, and more.
Fine for a quick sketch; not something to trust numerically until you've
filled those in.

### A detailed description

> "Hydropower plant. A power tunnel 800 m long, 3 m diameter, Manning
> 0.013, runs from an upstream reservoir at 500 m.asl. At the end of the
> tunnel there is a surge tank with a cross-section of 20 m² and a
> throttle orifice of 4 m². From the surge tank, a penstock 400 m long,
> 2 m diameter, wave speed 1200 m/s, feeds a Francis turbine discharging
> to a tailrace reservoir at 100 m.asl. The turbine is rated 50 MW at
> 300 rpm. Full load rejection at t = 5 s."

Here the AI has to guess very little, and the model comes back close to
what you intended. This is the level of detail worth aiming for on a
model you actually plan to run.

### The lesson

Give what you know; the AI will tell you what it assumed for the rest.
If a parameter matters to you, name it. Useful things to include when
you have them: **pipe lengths and diameters, reservoir levels, wave
speeds, machine ratings (flow, head, speed, power), and what transient
event you want** (pump trip, valve closure, load rejection, and when).

The bridge file itself contains several fully worked examples — a pump
trip, a turbine load rejection, and a deliberately minimal one — which
the AI uses as templates. You don't need to read them, but they are why
even a short description produces a sensible model.

---

## Describing your system with a diagram

You don't have to describe everything in words. If you already have a
**schematic of your system** — a sketch, a scheme from a report, a
diagram from another tool — you can give that image to the AI together
with the bridge file, instead of (or better, alongside) a written
description. Most modern AI assistants can read a diagram.

This works especially well for the part that is awkward to put into
words: the **layout**. "The tunnel branches into two penstocks feeding
two units that discharge into two separate reservoirs" is wordy and
easy to misread as a sentence, but obvious as a drawing. For branched
networks in particular, a clear diagram often conveys the topology
better than any paragraph.

> **A diagram carries more risk of silent misreading than text does.**
> When you type a number, it is exactly the number you meant; when the
> AI reads it off an image, it can misread it — and a wrong value that
> still loads and runs is the worst kind of error, because nothing
> flags it. So:
>
> - **Use a clear, high-resolution image.** Legible labels, readable
>   numbers, unambiguous symbols. A blurry photo of a whiteboard or a
>   tiny thumbnail invites misreads.
> - **Check what the AI understood.** Before trusting the model, confirm
>   it read the right *numbers* (diameters, lengths, levels), assigned
>   the right *component types* (a pump is not a turbine; a surge tank is
>   not an air vessel — these can look alike in a sketch), and got the
>   *flow direction* right through pumps, check valves and turbines.
> - **Add in words whatever the drawing doesn't show.** A layout diagram
>   rarely contains wave speeds, rotating inertia, specific speed, or
>   which transient to run and when — these are data, not geometry.
>   State them in the message alongside the image, or the AI will have
>   to guess them.

A convenient way to verify the reading: once you load the generated
model in Hydro-Canvas, the canvas shows its layout. Comparing that layout with
your original diagram is a quick, visual way to confirm the AI wired the
network up the way you intended — far easier than reading the file.

In short: a diagram is an excellent way to convey structure, a written
note is the way to convey the numbers that aren't on it, and the two
together — image plus a few lines of text — usually give the AI the most
to work from.

---

## What to check afterwards

The AI is good at structure and at sensible defaults, but a few
parameters strongly affect results and are easy to get wrong. When you
review the generated model in Hydro-Canvas, pay particular attention to anything
the assumptions report flagged, and especially to:

- **Wave speed** of each pipe — it depends on the pipe material, wall
  thickness, and how it's anchored, and it has a large effect on surge
  pressures. A generic guess is rarely exactly right.
- **Rotating inertia** of pumps and turbines — it varies enormously with
  machine size and drives how fast speed changes on a trip.
- **Pump specific speed / turbine characteristics** — these select the
  machine's actual behaviour curves; a wrong value means a wrong machine.
- **Elevations** — check the AI used the same reference (absolute
  m.asl vs. relative) you had in mind.

Some things the AI **cannot** generate at all — notably a turbine's hill
chart or a specific pump's curve family (these come from separate data
files). If your model needs one, the AI will tell you it's missing, and
you supply it in Hydro-Canvas.

---

## In short

- Describe your plant in words to any AI, together with the
  `vibemodelling.md` bridge file from Hydro-Canvas's `help/` folder.
- Get back a JSON input file plus a list of the assumptions made.
- Open it in Hydro-Canvas, **review it critically**, fix the parameters that
  matter, and run it.

Vibe-modelling gets you to a working starting point in minutes instead
of building from an empty canvas — as long as you treat that starting
point as a draft to verify, never as a finished model.
