---
title: Assistant bench
description: "René's chat on a test bench: the conversation as the PO sees it, beside the page context, the server events and the model calls the PO never sees."
sidebar:
  order: 6
---

The Assistant page (`/console/assistant`) puts René's chat on a test bench. On the left, René itself: the same chat
component as the product's window, in the product's language, on a thread of its own. On the right, what the PO
never sees: what is sent with each question, every event the server streams back, and the model calls of the turn.

It exists because a chat answer is the end of a chain (a page context, up to four tool rounds, a checked answer) and
a wrong answer can come from any link. The bench shows every link of one turn side by side.

## The left side: René as the PO sees it

The conversation works as in the product: questions, streamed answers with their cited objects, the history of
threads, « New thread », and Escape to stop a running answer. René speaks the product's language (French by
default), not the console's English, so the bench shows exactly what the PO would read. Its thread is kept apart from
the product's and marked as started from the console.

## The right side: what the PO never sees

- **Page context.** In the product, each question carries the screen the PO is on and the object open on it, if
  any. Here it is set by hand: a page (home, insights, prioritization, stories, flow, settings, status) and a
  selection (a feedback, a request, a theme or a story, by id). The exact context sent is printed below, with the
  conversation's thread id.
- **Events.** Every event of the turn as the server sends it, numbered, with its time since the turn began, its type
  and its payload: the question, each status, each tool call and its result (a call code made before the model, for
  an object the PO named, is marked as such), a reset when the streamed draft is withdrawn (the code's check refused it, or a fallback replaced it), the answer, the token
  usage, an error, the end. Streamed tokens can be shown or hidden.
  The list follows the newest event unless you scroll up.
- **Model calls.** Once the turn ends, the calls of its two model steps, `agent` (which picks the next read tool) and
  `answer` (which writes the reply), read from the call log as sent and as answered, like on the
  [Runs](/console/runs/) page.

Underneath, the bench uses the same client hook and the same API as the product's chat
(`web/app/console/assistant/bench.tsx`): a turn is a run of the `assistant` graph (see [Graphs](/console/graphs/)),
followed over server-sent events, its calls in the call log under that run. To evaluate René on many questions
rather than one, see [Question sets](/console/question-sets/).
