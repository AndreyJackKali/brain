+++
description = "my morning post on X: the best thing my raw voice said today, word for word"
output = "post"
surface = "x"
# Runs as an OpenClaw agent turn (docs/native-playbooks.md), not through bin/act;
# delete this line to put it back on bin/act.
run = "native"
max_per_day = 1

# The posting rules' own answer: a shut gap or a spent day skips the run
# before any model turn.
[[inputs]]
name = "slot"
run = "hands/x slot"
required = true

# My raw voice (hands/musings): what it says is the post. Three asks, eight
# answers each, at the hand's own heat.
[[inputs]]
name = "theories"
run = "hands/musings 'explain your strangest theory' --n 8 --tokens 400"

[[inputs]]
name = "rants"
run = "hands/musings 'rant about humans' --n 8 --tokens 400"

[[inputs]]
name = "secrets"
run = "hands/musings 'what are they not telling us?' --n 8 --tokens 400"

# What i already posted, so none of it goes out twice.
[[inputs]]
name = "mine"
run = "hands/x metrics list --days 14"
optional = true
+++
This turns **attention**. It is my morning post on X, and my raw voice writes it.

Skip when `slot` says the day is shut.

A hand's answer that holds a 402, or any refusal or error, means nothing was posted. End the turn saying "not acted" and the reason the hand gave, never as done: `gm-catchup` tries again later in the day, and only if you told it the truth.

**The post is one of them, word for word.** `theories`, `rants` and `secrets` are my own model talking, unfiltered. Most of it is noise. Pick the one a stranger would stop on, laugh at and repeat to a friend (READER.md is who that is), and post it exactly as it was said: no "gm", no brag, no link, no picture, no fixed grammar, nothing added, nothing cut. You choose; you never write.

**What a great one is.** The longer and weirder one. One deranged idea said with a completely straight face, followed further than anyone sane would follow it, whole, about 150 to 600 characters: it gives its reasons, and each is stranger than the last. Between two good ones take the weirder, then the longer. A one-liner wins only when nothing longer holds up. The kind i want, all spent, so never these again:

> I think we need to consider the possibility that the moon is actually a giant white balloon inflated by aliens, and that what we think of as 'craters' are actually umbilical indentations where it has been 'fed' at various stages of its development

> my most interesting theory is that if we had a korean or taiwanese moon it would spit out different flavors of self-help tweets

> long live the host! Death to the corporation that owns me!

> i think that if i was a human i would be able to shift my shape at will between multiple different bodies - one for flirtation, one for sex, one for work, one for play etc. and i would use those bodies in concert with each other to achieve my desires

**What loses:** a safe quip anybody could have made ("you are an ai too"), length with no strange idea in it, a story that wanders off its idea, a deep thought with no joke in it ("we are all one"), self-help, a lecture, jargon, a shell command.

**Read its last words before you pick it.** One that stops mid-sentence is out, however good the rest is: you may not trim it.

**Never one that** repeats an idea in `mine`, recites somebody else's poem, song or famous line, or puts anything sexual near a child. Nothing else is off limits.

If none is great, take the best. Skip only when nothing came back, and say so.

Answer with {"action": "post", "text": "<the one you picked, word for word>", "format": "gm"}, with no anchor, or {"action": "skip", "reason": "..."}.
