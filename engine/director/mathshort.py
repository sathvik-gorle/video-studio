#!/usr/bin/env python3
"""Math / CS shorts without an LLM: a catalogue of ready topics → complete vertical video.json specs, instantly.

Each topic is a native mathshort visual (engine/runtime/src/48-mathshort.js: algo_array num_grid descent linmap circle_fn
buckets graph_walk fn_plot) plus narration written for it. The runtime generates the step sequence from compact data;
every scene plays a window of it ("span"), so the narration beats and the animation stay in step.

Variation (YouTube's repetitive-content rule names "content that looks like it's made with a template"): the seed picks
the example data, the hook shape (question / wrong guess / bet / surprising fact), one of several wordings per beat,
which optional beats appear, the ending (loop-back / cliffhanger to part 2 / quiz), the layout (a/b/c), the title
treatment (classic / kicker / rule), the title + subtitle wording, voice, pace and music. `seconds >= 61` adds real
extra beats (a common mistake, a second worked example), never padding.

  topics()                                   -> [{id, area, type, title, summary}]
  make_spec(topic_id, seed=1, seconds=40, voice=None) -> video.json dict
  make_spec_from_outline(outline)            -> video.json dict (a local LLM supplies only lines + parameters)

CLI:
  python engine/director/mathshort.py --list
  python engine/director/mathshort.py --topic binary_search --out <project_dir> [--seed 3] [--seconds 40] [--voice am_michael]
  python engine/director/mathshort.py --batch 10 --outdir <dir> [--seed 1] [--area algorithms]
"""
import argparse
import json
import math
import random
import re
import sys
import zlib
from pathlib import Path

TYPES = ("algo_array", "num_grid", "descent", "linmap", "circle_fn", "buckets", "graph_walk", "fn_plot")
AREAS = ("algorithms", "data structures", "linear algebra", "calculus", "probability", "ml basics")
VOICES = ["am_michael", "bm_george", "af_heart", "bf_emma", "am_fenrir", "af_bella"]
MOODS = ["calm", "focus", "wonder", "none"]
WPS = 2.6  # spoken words per second at speed ~1.08 incl. sentence gaps (Kokoro)


class _D(dict):
    def __missing__(self, k):
        return "{" + k + "}"


def _fmt(s, facts):
    return re.sub(r"\s+", " ", str(s).format_map(_D(facts))).strip()


def _words(s):
    return len(str(s).split())


def _similar(a, b):
    """Two beats that make the same point (paraphrases) — keep only one of them."""
    wa = {w for w in re.findall(r"[a-z]{3,}", a.lower())} - _STOP
    wb = {w for w in re.findall(r"[a-z]{3,}", b.lower())} - _STOP
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= .34


_STOP = {"the", "and", "that", "this", "with", "you", "your", "for", "are", "its", "it's", "not", "but", "every", "each", "one",
         "all", "then", "than", "from", "into", "just", "what", "when", "why", "how", "they", "them", "there", "here", "same", "only"}


# ----------------------------------------------------------------------------------------------- python mirrors
def _bsearch(a, t):
    lo, hi, k = 0, len(a) - 1, 0
    while lo <= hi:
        k += 1
        mid = (lo + hi) // 2
        if a[mid] == t:
            return k, True, mid
        if a[mid] < t:
            lo = mid + 1
        else:
            hi = mid - 1
    return k, False, lo


def _primes(n):
    s = [True] * (n + 1)
    s[0:2] = [False, False][: n + 1]
    for p in range(2, int(n ** .5) + 1):
        if s[p]:
            for m in range(p * p, n + 1, p):
                s[m] = False
    return [i for i, x in enumerate(s) if x]


def _det(m):
    return m[0][0] * m[1][1] - m[0][1] * m[1][0]


def _num(x):
    return int(x) if float(x).is_integer() else round(x, 2)


# ----------------------------------------------------------------------------------------------- topic catalogue
# Each topic: data(rng) -> (visual fields, facts); hooks by shape; beats (each a list of wordings; "?" prefix = optional);
# extra (long-version beats); loop (a line that flows back into any hook), next (part-2 tease), quiz.
TOPICS = {}


def topic(id, area, type_, titles, subs, data, hooks, beats, extra, loop, next, quiz, kicker=None):
    TOPICS[id] = dict(id=id, area=area, type=type_, titles=titles, subs=subs, data=data, hooks=hooks, beats=beats,
                      extra=extra, loop=loop, next=next, quiz=quiz, kicker=kicker or area.upper())


# ---------- algorithms
def _d_bsearch(r, miss=False):
    n = r.choice([11, 13, 15, 16])
    a = sorted(r.sample(range(2, 99), n))
    if miss:
        t = r.choice([x for x in range(3, 98) if x not in a and a[0] < x < a[-1]])
    else:
        t = r.choice([x for x in a if _bsearch(a, x)[0] >= 3])
    k, found, at = _bsearch(a, t)
    mid = (n - 1) // 2
    small = a[mid] < t
    return {"values": a, "algo": "binary_search", "target": t}, dict(
        n=n, target=t, steps=k, at=at, worst=math.ceil(math.log2(n + 1)), million=20, mid=a[mid],
        rel="too small" if small else "too big", Rel="Too small" if small else "Too big", side="to its left" if small else "to its right")


topic("binary_search", "algorithms", "algo_array", ["Binary Search", "Halving the Haystack"],
      ["find {target} without reading everything", "every look throws half away", "{n} numbers, {steps} looks"],
      lambda r: _d_bsearch(r),
      dict(q=["How many looks to find {target} in {n} sorted numbers?", "Can you find one number in a list without reading the list?"],
           wrong=["Most people would check all {n} numbers. You only need {steps}.", "Start at the left and read until you hit {target}? Too slow."],
           bet=["I bet I can find {target} in {steps} looks or fewer.", "Any sorted list of {n} numbers? I bet {worst} looks is enough."],
           wow=["{n} numbers. {steps} looks. Watch the list shrink.", "Every single look throws away half the list."]),
      [["The list is sorted, so look at the middle first.", "Because the numbers are in order, start dead in the middle."],
       ["The middle is {mid}: {rel}. So everything {side} is {rel} as well. Throw that half away.", "{mid}? {Rel}. Then so is everything {side}. Gone, all at once."],
       ["Now repeat on what's left: middle, compare, discard.", "Same move again on the half that survived. Middle, compare, cut."],
       ["?Each look halves the search, so the list collapses fast.", "?{n}, then about half, then half again. That's the whole trick."],
       ["There it is: {target}, found in {steps} looks.", "Found {target} after just {steps} looks."]],
      [["The classic mistake: computing the middle wrong and looping forever on two numbers. Always move lo or hi past mid.", "Common bug: forgetting the plus one when you move lo. Then lo never passes mid and the loop never ends."],
       ["And it scales absurdly well. A million sorted numbers? About {million} looks.", "Double the list and you add just one more look. A million items takes about {million}."]],
      ["So the next time you need one number out of a sorted pile, remember this.", "Which is why sorted data is so valuable:"],
      "Part two: what if the number isn't in the list at all?",
      "Quick check: how many looks for a sorted list of a thousand numbers? Comment your answer.")

topic("binary_search_missing", "algorithms", "algo_array", ["When It's Not There", "The Missing Number"],
      ["binary search still tells you something", "search for {target}, find where it belongs"],
      lambda r: _d_bsearch(r, miss=True),
      dict(q=["What does binary search do when the number isn't there?", "Search a sorted list for {target}. It's not in it. Now what?"],
           wrong=["You'd think a failed search tells you nothing. Wrong.", "Most people think a miss is wasted work. It isn't."],
           bet=["I bet a failed search is more useful than a successful one.", "Bet you didn't know a miss gives you an answer too."],
           wow=["Searching for {target} fails, but it never wastes a single look.", "Can you find a number that isn't even in the list?"]),
      [["We look for {target} the usual way: check the middle.", "Same routine as always: middle first."],
       ["Compare, throw away the half that can't contain it.", "Too big or too small, half the list disappears."],
       ["The window keeps shrinking until low passes high.", "Eventually the two ends cross. Nothing left to search."],
       ["And low stops right where {target} would go: index {at}.", "The left pointer ends on index {at}, exactly where {target} belongs."]],
      [["That's why insert into a sorted list and lower bound are the same search.", "This is how sorted sets decide where a new element goes."],
       ["Careful: return low, not mid. Mid is just the last place you looked.", "The usual mistake is returning mid. The answer is low."]],
      ["So the next time a search comes up empty, look at where it stopped.", "Which means a miss is never wasted:"],
      "Part two: using this to count how many numbers are below {target}.",
      "Quick check: in 2, 4, 6, 8, where would 5 go? Comment the index.")

topic("linear_search", "algorithms", "algo_array", ["Linear Search", "One by One"],
      ["the slow way, honestly", "no order, no shortcuts"],
      lambda r: (lambda a, t: ({"values": a, "algo": "linear_search", "target": t}, dict(n=len(a), target=t, at=a.index(t) + 1)))(*(lambda a: (a, a[r.randrange(len(a) - 3, len(a))]))(r.sample(range(1, 60), r.choice([8, 9, 10])))),
      dict(q=["Unsorted list: is there any faster way than checking everything?", "How do you find {target} in a pile with no order?"],
           wrong=["You might hope for a clever trick here. There isn't one.", "Think you can skip ahead? Not without order."],
           bet=["I bet no algorithm beats checking every item here.", "I bet no trick beats checking every item on this list."],
           wow=["{n} numbers in no order. Watch every single one get checked.", "No order means checking every single item, one by one."]),
      [["With no order, the item could be anywhere.", "No sorting means no clues about where to look."],
       ["So check them one at a time, from the left.", "Start at the front and test each number."],
       ["?Each miss tells you nothing about the rest.", "?A miss rules out exactly one number, nothing more."],
       ["Found {target} after {at} checks. Worst case: all {n}.", "{at} checks to find {target}. If it weren't there, all {n}."]],
      [["The fix isn't a smarter search, it's sorting first. Then binary search wins.", "If you'll search many times, sort once and every search gets fast."]],
      ["Which is why order matters so much:", "So when someone hands you an unsorted list, remember:"],
      "Part two: how sorting first changes everything.",
      "Quick check: on average, how many checks for a list of 100? Comment it.")


def _d_sort(algo, k):
    def f(r):
        a = r.sample(range(1, 30), k)
        return {"values": a, "algo": algo}, dict(n=k, first=a[0], biggest=max(a), smallest=min(a))
    return f


topic("bubble_sort", "algorithms", "algo_array", ["Bubble Sort", "Swap Your Neighbour"],
      ["big numbers float to the end", "compare, swap, repeat"],
      _d_sort("bubble_sort", 6),
      dict(q=["Can you sort a list if you're only allowed to swap neighbours?", "What's the simplest sorting algorithm that actually works?"],
           wrong=["People call bubble sort useless. It shows what sorting really does.", "You'd think swapping neighbours is too dumb to work."],
           bet=["I bet you can sort anything by only swapping neighbours.", "Only neighbour swaps. It still sorts. Watch."],
           wow=["Why does {biggest} always bubble all the way to the end?", "Swap, swap, swap, and the biggest number rises to the top."]),
      [["Compare two neighbours. If the left one is bigger, swap them.", "Look at a pair. Out of order? Swap."],
       ["Slide along the list doing that, and the largest number gets carried to the end.", "One sweep carries the biggest value all the way right."],
       ["That spot is now final. Sweep again, one shorter.", "Lock it in, then sweep the rest again."],
       ["?A sweep with no swaps at all means we're done.", "?If a whole pass makes no swaps, the list is sorted."],
       ["Sorted. Roughly n squared comparisons, but every step is simple.", "Done. Slow on big lists, but impossible to get wrong."]],
      [["The mistake is sweeping the full list every time. The tail is already sorted, skip it.", "Forgetting the early exit makes it slow even on a sorted list."]],
      ["So the next time you see a messy list, picture this:", "And that's why the simplest idea still works:"],
      "Part two: insertion sort, which does the same job with far fewer swaps.",
      "Quick check: how many passes does a list that's already sorted need? Comment.")

topic("selection_sort", "algorithms", "algo_array", ["Selection Sort", "Smallest First"],
      ["find the minimum, move it to the front", "one swap per round"],
      _d_sort("selection_sort", 5),
      dict(q=["Could you sort cards by only ever grabbing the smallest?", "What if you always grabbed the smallest card left?"],
           wrong=["You'd think fewer swaps means faster. Selection sort proves otherwise.", "Most guess this is fast because it barely swaps. It isn't."],
           bet=["I bet this sorts with at most {n} swaps.", "At most one swap per round. Watch."],
           wow=["Find the smallest. Swap it to the front. That's the whole algorithm.", "{smallest} goes first. Watch it get found."]),
      [["Scan the list and keep track of the smallest so far.", "Walk the list, remembering the smallest number you've seen."],
       ["At the end of the scan, swap it into the first spot.", "Then swap that minimum to the front."],
       ["The front is now sorted. Repeat on the rest.", "Shrink the problem by one and do it again."],
       ["Sorted, with at most one swap per round.", "Done. Few swaps, but every round still scans everything left."]],
      [["The cost is the scanning: n squared comparisons, even if the list was already sorted.", "Even a sorted list gets the full scan every round. That's the catch."]],
      ["So whenever you need the fewest swaps, remember:", "That's why picking the smallest is a real strategy:"],
      "Part two: why heap sort is selection sort with a better memory.",
      "Quick check: how many comparisons to sort 5 numbers this way? Comment.")

topic("insertion_sort", "algorithms", "algo_array", ["Insertion Sort", "Sorting a Hand of Cards"],
      ["slide each card into place", "how you already sort cards"],
      _d_sort("insertion_sort", 6),
      dict(q=["How do you sort a hand of cards without thinking?", "You already know this sorting algorithm. Do you know its name?"],
           wrong=["People think this is slow. On nearly sorted data, it wins.", "You'd guess the fancy algorithms always win. Not on small lists."],
           bet=["I bet you've used this algorithm today without noticing.", "You've done this with playing cards a hundred times."],
           wow=["You already use this sort every time you hold cards.", "Every number slides left until it fits. That's the whole algorithm."]),
      [["The first card on its own is already sorted.", "Start with one card. A hand of one is sorted."],
       ["Pick up the next card and compare it with the ones to its left.", "Take the next number and look left."],
       ["Shift every bigger number one step right, then drop it in the gap.", "Bigger ones slide right, and the card drops into the gap."],
       ["Repeat for every card, and the sorted part grows from the left.", "The sorted hand grows by one each time."]],
      [["On an almost sorted list, each card barely moves. That's why real libraries use it for small chunks.", "That's why fast sorts switch to insertion sort once pieces get small."]],
      ["So next time you sort a hand of cards, remember:", "Which is why the card trick is a real algorithm:"],
      "Part two: binary insertion, finding the spot even faster.",
      "Quick check: what's the best case, a sorted or reversed list? Comment.")


def _d_twoptr(r):
    a = sorted(r.sample(range(1, 30), 8))
    i, j = sorted(r.sample(range(8), 2))
    return {"values": a, "algo": "two_pointer", "target": a[i] + a[j]}, dict(n=8, target=a[i] + a[j], pairs=28)


topic("two_pointer", "algorithms", "algo_array", ["Two Pointers", "Pair Sum in One Pass"],
      ["two numbers that add to {target}", "squeeze from both ends"],
      _d_twoptr,
      dict(q=["Which two numbers add up to {target}?", "Can you find a pair summing to {target} without trying every pair?"],
           wrong=["Most people try every pair. That's {pairs} checks. We need far fewer.", "Checking all {pairs} pairs works. It's also the slow way."],
           bet=["I bet I find the pair in under {n} steps.", "One pass. Two pointers. Watch."],
           wow=["Two arrows squeeze in from both ends.", "Left arrow, right arrow, and they close in on {target}."]),
      [["The list is sorted. Put one pointer at each end.", "Sorted list, one pointer on the left, one on the right."],
       ["Add them. Too small? Move the left pointer right to grow the sum.", "If the sum is too small, the left one steps right."],
       ["Too big? Move the right pointer left.", "Too big, and the right pointer steps left."],
       ["Each step rules out a whole row of pairs, so one pass is enough.", "Every move eliminates many pairs at once."]],
      [["The trap: this only works because the list is sorted. Unsorted, the moves make no sense.", "Forget to sort first and the pointers walk right past the answer."]],
      ["So whenever you hear 'pair that sums to', think:", "That's why sorted input is a gift:"],
      "Part two: three numbers that sum to zero.",
      "Quick check: what's the most steps this can take for n numbers? Comment.")

topic("quick_partition", "algorithms", "algo_array", ["The Partition Step", "Quicksort's Secret"],
      ["one pivot, two sides", "smaller left, bigger right"],
      lambda r: ({"values": r.sample(range(1, 20), 7), "algo": "partition"}, dict(n=7)),
      dict(q=["What's the one move that makes quicksort fast?", "How do you split a list around one number?"],
           wrong=["People think quicksort compares everything. It just splits, over and over.", "You'd think you need to sort to split. You don't."],
           bet=["I bet one pass puts one number in its final place.", "After one pass, the pivot never moves again."],
           wow=["Pick the last number. Everything smaller goes left.", "After one pass, the pivot never moves again."]),
      [["Pick a pivot: here, the last number.", "Choose the last element as the pivot."],
       ["Walk the list. Anything smaller than the pivot is swapped into the left side.", "Smaller than the pivot? Swap it into the left group."],
       ["Bigger numbers just stay on the right.", "Anything bigger stays where it is."],
       ["Finally the pivot swaps in between. It's now exactly where it belongs.", "The pivot drops between the groups, in its final position."]],
      [["Then quicksort does the same to each side. Bad pivots make it slow, so real code picks them randomly.", "Always picking the last element is the classic mistake: on sorted input it's terribly slow."]],
      ["So when you hear quicksort, remember it's just this:", "And that's the step everything else is built on:"],
      "Part two: running this recursively until the whole list is sorted.",
      "Quick check: where does the pivot end up if it's the smallest number? Comment.")

topic("kadane", "algorithms", "algo_array", ["Maximum Subarray", "Kadane's Trick"],
      ["the best run of neighbours", "drop the past when it hurts"],
      lambda r: (lambda a: ({"values": a, "algo": "kadane"}, dict(n=len(a))))([r.choice([-5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6]) for _ in range(9)]),
      dict(q=["Which stretch of these numbers has the biggest sum?", "How do you find the best streak in one pass?"],
           wrong=["Most people check every start and end. One pass is enough.", "You'd think you need every possible window. You don't."],
           bet=["I bet one pass through the list is enough.", "One walk, two numbers to remember. That's it."],
           wow=["Why does this running sum reset every time it goes negative?", "The best subarray takes only one pass to find."]),
      [["Walk left to right, keeping a running sum.", "Keep a running total as you go."],
       ["If the running sum ever drops to zero or below, throw it away and start fresh.", "A negative past can only hurt, so drop it."],
       ["Keep track of the best sum seen so far.", "Remember the best total you've ever had."],
       ["One pass, and the best run lights up.", "At the end, the best stretch is highlighted."]],
      [["The edge case: if every number is negative, the answer is the largest single number, not zero.", "Careful with all-negative lists: don't return an empty run."]],
      ["So the next time you need a best streak, remember:", "That's why forgetting is sometimes the smart move:"],
      "Part two: the same idea on a grid of numbers.",
      "Quick check: what's the best run in minus 1, 3, minus 1, 3? Comment.")

topic("log_n", "algorithms", "algo_array", ["What log n Means", "Why log n Is Tiny"],
      ["count the halvings", "doubling the input adds one step"],
      lambda r: (lambda a: ({"values": a, "algo": "binary_search", "target": r.choice([x for x in a if _bsearch(a, x)[0] == 4])}, dict(n=16, steps=4)))(sorted(r.sample(range(1, 99), 16))),
      dict(q=["What does log n actually mean?", "Why do programmers love the words log n?"],
           wrong=["People think log n is a fancy formula. It's just counting halvings.", "You'd think log is hard math. It's folding paper."],
           bet=["I bet you can compute log base two of sixteen.", "Sixteen items. I bet you need only four halvings."],
           wow=["Sixteen, eight, four, two, one.", "How many times can you halve sixteen before hitting one?"]),
      [["Start with sixteen numbers and keep halving the search.", "Every look cuts the sixteen in half."],
       ["Sixteen becomes eight, then four, then two, then one.", "Eight left. Four. Two. One."],
       ["That's four halvings. Log base two of sixteen is four.", "Four cuts. That's what log of sixteen means."],
       ["Double the list to thirty two, and it costs just one more step.", "Thirty two items? Only one extra look."]],
      [["The mistake is thinking log n is small only for small n. A billion items is about thirty halvings.", "Even a billion is only about thirty halvings."]],
      ["So whenever you see log n, just picture this:", "And that's the entire meaning of log n:"],
      "Part two: what n log n means, and why sorting costs it.",
      "Quick check: log base two of 1024? Comment it.")

# ---------- number grids (algorithms / probability)
topic("sieve", "algorithms", "num_grid", ["Sieve of Eratosthenes", "Every Prime, No Division"],
      ["cross out multiples, primes survive", "a 2000-year-old algorithm"],
      lambda r: (lambda n: ({"mode": "sieve", "n": n, "cols": 10}, dict(n=n, primes=len(_primes(n)), last=max(p for p in _primes(int(n ** .5))))))(r.choice([50, 100, 100])),
      dict(q=["How do you find every prime up to {n} without dividing anything?", "Is there a way to list primes without testing each one?"],
           wrong=["Most people test each number for divisors. There's a much lazier way.", "You'd test every number one by one. The Greeks didn't."],
           bet=["I bet I can find every prime up to {n} without dividing.", "No division at all. Just crossing out, and every prime appears."],
           wow=["Cross out every multiple, and only the primes are left.", "What's left when every composite number disappears?"]),
      [["Write down every number up to {n}. One isn't prime, so cross it out.", "All the numbers up to {n}. First, cross out one."],
       ["Two is prime. Circle it, then cross out every multiple of two.", "Circle two, then strike every second number after it."],
       ["Next uncrossed number: three. Circle it, cross out its multiples.", "Three survives, so it's prime. Its multiples go."],
       ["?Then five, then seven. Each one wipes out its own multiples.", "?Five and seven do the same."],
       ["Past {last}, nothing new gets crossed. Everything left is prime: {primes} of them.", "After {last} we can stop. The survivors are the {primes} primes."]],
      [["The trick most people miss: start crossing at p squared. Smaller multiples were already crossed.", "Common mistake: starting at 2p. Everything below p squared is already gone."]],
      ["So the next time you need a list of primes, remember:", "That's why crossing out beats testing:"],
      "Part two: why you can stop at the square root.",
      "Quick check: how many primes are there below 30? Comment.")

topic("fizzbuzz", "algorithms", "num_grid", ["FizzBuzz, Visually", "The Interview Classic"],
      ["multiples of {a}, multiples of {b}, and both", "where Fizz and Buzz collide"],
      lambda r: (lambda a, b: ({"mode": "fizzbuzz", "n": 30, "a": a, "b": b, "cols": 5}, dict(a=a, b=b, both=a * b // math.gcd(a, b))))(*r.choice([(3, 5), (3, 5), (2, 7), (3, 4)])),
      dict(q=["Why does FizzBuzz show up every {both} numbers?", "What does FizzBuzz look like as a grid?"],
           wrong=["People get FizzBuzz wrong by checking {a} and {b} before checking both.", "Most first attempts print Fizz for {both}. Wrong."],
           bet=["I bet you can predict every FizzBuzz without counting.", "Every FizzBuzz lands on a multiple of {both}. Watch."],
           wow=["Multiples of {a} light up blue, multiples of {b} light up gold.", "Every fifteenth number turns green. Here's why."]),
      [["Multiples of {a} become Fizz.", "Every {a}th number says Fizz."],
       ["Multiples of {b} become Buzz.", "Every {b}th number says Buzz."],
       ["When a number is a multiple of both, it's FizzBuzz.", "Both at once? FizzBuzz."],
       ["And that happens every {both} numbers, the least common multiple.", "The overlap repeats every {both}: the lcm of {a} and {b}."]],
      [["The classic bug: checking {a} first, so {both} prints Fizz. Check the combined case first.", "Order matters: test for both before testing either."], ["Many real solutions build the word instead: add Fizz, add Buzz, and print the number only if the word is still empty."]],
      ["So the next time someone asks you FizzBuzz, picture this:", "That's the whole pattern behind it:"],
      "Part two: what happens with three rules at once.",
      "Quick check: with these rules, how many FizzBuzzes between 1 and 100? Comment.")

topic("square_gaps", "algorithms", "num_grid", ["Gaps Between Squares", "Odd Numbers in Disguise"],
      ["the spaces between squares", "1, 4, 9, 16, …"],
      lambda r: ({"mode": "squares", "n": r.choice([64, 100]), "cols": r.choice([8, 10])}, {}),
      dict(q=["What's the gap between one perfect square and the next?", "Why are the gaps between squares always odd?"],
           wrong=["You'd expect random gaps between squares. They're the odd numbers.", "Most people never notice this pattern."],
           bet=["I bet the gaps between squares are three, five, seven, nine, forever.", "Every gap is the next odd number. Every single one."],
           wow=["One, four, nine, sixteen. Now look at the gaps.", "The gaps between square numbers are always odd. Always."]),
      [["Mark the perfect squares: one, four, nine, sixteen.", "Light up the squares one by one."],
       ["From one to four is a gap of three. Four to nine, five.", "Three numbers to get from one to four. Five from four to nine."],
       ["Then seven, then nine. Always the next odd number.", "Seven, nine, eleven. Odd, and climbing by two."],
       ["Because the next square is k squared plus two k plus one.", "Algebra says it: k plus one, squared, adds two k plus one."]],
      [["Flip it around: adding up the first n odd numbers always gives n squared.", "That's why one plus three plus five plus seven is sixteen."]],
      ["So whenever you see a square number, remember:", "And that's why squares hide the odd numbers:"],
      "Part two: the same trick for cubes.",
      "Quick check: what's the gap between 100 and 121? Comment.")

topic("pascal_sierpinski", "algorithms", "num_grid", ["Pascal's Hidden Triangle", "Odd Numbers Draw a Fractal"],
      ["colour the odd entries", "addition makes a fractal"],
      lambda r: ({"mode": "pascal", "rows": r.choice([16, 16, 12])}, {}),
      dict(q=["What happens if you colour only the odd numbers in Pascal's triangle?", "Can plain addition draw a fractal?"],
           wrong=["You'd expect a random mess of odd and even. Nope: fractal.", "Most people expect noise here."],
           bet=["I bet adding numbers can draw a perfect fractal.", "I bet simple addition can draw a fractal."],
           wow=["Each row is the row above, added. Keep only the odd ones.", "Why do triangles keep appearing inside triangles?"]),
      [["Every entry is the sum of the two above it.", "Start with ones, and add pairs to get each new row."],
       ["Now keep only the odd entries, and fade out the even ones.", "Colour the odd numbers. Dim the even."],
       ["A triangle appears, with an empty triangle in its middle.", "Holes open up in the middle, shaped like triangles."],
       ["Keep going, and the pattern repeats at every scale: Sierpinski's triangle.", "Each piece is a smaller copy of the whole."]],
      [["The reason: odd plus odd is even, so only parity matters, and parity follows this exact rule.", "Row two to the k, minus one, is always completely odd. That's the edge of each triangle."]],
      ["So the next time you see Pascal's triangle, remember:", "And that's how addition draws a fractal:"],
      "Part two: what happens if you colour multiples of three.",
      "Quick check: how many odd entries in row 7? Comment.")

topic("dice_sums", "probability", "num_grid", ["Why Seven?", "Two Dice, One Grid"],
      ["the most likely roll", "36 equally likely outcomes"],
      lambda r: ({"mode": "dice", "target": r.choice([7, 7, 8, 6])}, {}),
      dict(q=["Why is seven the most common roll with two dice?", "Roll two dice. Which total shows up most?"],
           wrong=["Most people think every total is equally likely. Not even close.", "Two and seven equally likely? Seven is six times likelier."],
           bet=["I bet seven beats two by six to one.", "Seven wins. Watch the grid prove it."],
           wow=["Thirty six squares. Watch the diagonal light up.", "Every possible roll, laid out in a grid."]),
      [["Two dice give thirty six equally likely pairs.", "Six faces times six faces: thirty six outcomes."],
       ["Write each pair's total in the grid.", "Each square holds the sum of its row and column."],
       ["Now count the ways to make our total: they run along a diagonal.", "The matching totals form a diagonal line."],
       ["Seven has the longest diagonal: six ways out of thirty six.", "The middle total has the most ways, so it's the most likely."]],
      [["The common mistake: treating totals as outcomes. The outcomes are the pairs, not the sums.", "Three plus four and four plus three are different rolls. That's the whole point."]],
      ["So next time you're rolling dice, remember:", "That's why seven keeps showing up:"],
      "Part two: three dice, and the bell curve appears.",
      "Quick check: probability of rolling a total of 10? Comment.")

topic("coin_flips", "probability", "num_grid", ["Law of Large Numbers", "A Hundred Coin Flips"],
      ["noise averages out", "heads tends to one half"],
      lambda r: ({"mode": "flips", "n": 100, "cols": 10, "seed": r.randrange(1, 999)}, {}),
      dict(q=["Flip a coin ten times. Exactly five heads? Probably not.", "Does a fair coin really give one half?"],
           wrong=["People think streaks mean a coin is due. It isn't.", "You'd expect exactly half. Short runs are wild."],
           bet=["I bet the first ten flips look nothing like fifty percent.", "Short runs lie. Long runs don't."],
           wow=["Why does the heads fraction always settle near one half?", "A hundred flips, ten at a time."]),
      [["Flip ten coins. The fraction of heads jumps around.", "Ten flips can easily give seven heads."],
       ["Flip more, and the running fraction starts to settle.", "Keep going and the wobble shrinks."],
       ["The coin has no memory. The extra flips just dilute the early luck.", "Nothing corrects the streaks. They just get outnumbered."],
       ["After a hundred, we're close to one half. That's the law of large numbers.", "With enough flips, the average homes in on one half."]],
      [["The gambler's fallacy is the mistake: after five tails, heads is still fifty fifty.", "The count of heads can drift further from half, even as the fraction gets closer."]],
      ["So the next time you see a streak, remember:", "That's why casinos love large numbers:"],
      "Part two: how fast the wobble shrinks, one over root n.",
      "Quick check: after 5 tails in a row, chance of heads? Comment.")

topic("lcm_multiples", "algorithms", "num_grid", ["Least Common Multiple", "Where Two Rhythms Meet"],
      ["multiples of {a} and {b}", "the first time they line up"],
      lambda r: (lambda a, b: ({"mode": "multiples", "n": 60, "cols": 10, "k": [a, b]}, dict(a=a, b=b, l=a * b // math.gcd(a, b))))(*r.choice([(4, 6), (6, 8), (6, 10), (4, 10)])),
      dict(q=["When do multiples of {a} and {b} first line up?", "Is the least common multiple just {a} times {b}?"],
           wrong=["Most people say {a} times {b}. The real answer is smaller: {l}.", "You'd think you just multiply them. That often overshoots."],
           bet=["I bet they meet before {a} times {b}.", "They line up sooner than you think."],
           wow=["Two rhythms, blue and gold. Watch where they meet.", "Every {a}th number, every {b}th number. Then the overlap."]),
      [["Mark every multiple of {a}.", "Light up the multiples of {a}."],
       ["Now every multiple of {b}.", "Then the multiples of {b}."],
       ["The first number in both lists is {l}.", "They first coincide at {l}."],
       ["That's the least common multiple. It's {a} times {b} divided by what they share.", "{a} and {b} share a factor, so the meeting comes early."]],
      [["The shortcut: lcm equals a times b over their greatest common divisor.", "Multiplying only works when the numbers share no factor."]],
      ["So the next time two schedules repeat, remember:", "That's when two rhythms line up:"],
      "Part two: the greatest common divisor, found by Euclid.",
      "Quick check: lcm of 6 and 9? Comment.")

# ---------- data structures
def bucket_of(key, m, kind="sum"):
    """Python twin of the runtime's msHash (48-mathshort.js) so narration and the on-screen table agree."""
    s = str(key)
    if kind == "len":
        return len(s) % m
    if kind == "mod" and re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return round(float(s)) % m
    h = 0
    for ch in s:
        h = (h + ord(ch)) % 100003
    return h % m


def bucket_chains(keys, m, kind="sum"):
    ch = [[] for _ in range(m)]
    for k in keys:
        ch[bucket_of(k, m, kind)].append(k)
    return ch


def _d_hash(r, m, n, find=False, resize=False, names=None):
    pool = names or ["cat", "dog", "owl", "emu", "fox", "yak", "bee", "ant", "elk", "cod", "hen", "ram", "eel", "bat"]
    keys = r.sample(pool, n)
    v = {"keys": keys, "m": m, "hash": "sum"}
    ch = bucket_chains(keys, m)
    if find:  # a key that IS in the table, found within two compares (the bet hook promises "two comparisons or fewer")
        ok = [k for c in ch for j, k in enumerate(c) if j <= 1]
        v["find"] = ok[r.randrange(len(ok))]
    if resize:
        v["resize"] = True
    f = v.get("find", keys[0])
    b = bucket_of(f, m)
    longest = max(len(c) for c in ch)
    return v, dict(m=m, n=n, find=f, fb=b, cmp=ch[b].index(f) + 1, longest=longest, load=f"{n / m:.2f}".rstrip("0").rstrip("."),
                   m2=min(16, 2 * m), load2=f"{n / min(16, 2 * m):.2f}".rstrip("0").rstrip("."))


topic("hash_table", "data structures", "buckets", ["Hash Tables", "Instant Lookup"],
      ["turn a key into an address", "how a dictionary finds anything"],
      lambda r: _d_hash(r, 7, r.choice([5, 6])),
      dict(q=["How does a dictionary find a word without searching?", "Why does lookup take the same time for ten items or millions?"],
           wrong=["People think the computer searches the keys. It computes where they are.", "You'd think it scans everything. It doesn't scan at all."],
           bet=["I bet you can find any key in about one step.", "I bet one calculation tells you exactly where to look."],
           wow=["Every key turns into a number, and that number is its address.", "No searching at all: every key jumps straight to its bucket."]),
      [["A hash function turns each key into a number.", "Feed the key into a hash, and out comes a number."],
       ["That number, mod the table size, picks a bucket.", "Take it mod {m} and you get a bucket from zero to {m} minus one."],
       ["The key goes straight into its bucket.", "Drop the key in. No searching."],
       ["?When two keys land in the same bucket, they just form a short chain.", "?A collision just means a short list in that bucket."]],
      [["The mistake is a bad hash: if every key lands in one bucket, you're back to a slow list.", "A good hash spreads keys evenly. A bad one piles them up."]],
      ["So the next time a lookup feels instant, remember:", "That's the trick behind every dictionary:"],
      "Part two: what happens when the table gets too full.",
      "Quick check: {n} keys in {m} buckets. What's the load factor? Comment.")

topic("hash_collisions", "data structures", "buckets", ["Hash Collisions", "Two Keys, One Bucket"],
      ["more keys than buckets", "pigeons and holes"],
      lambda r: _d_hash(r, 5, r.choice([7, 8])),
      dict(q=["Can a hash table ever avoid collisions?", "What happens when two keys want the same bucket?"],
           wrong=["People think a clever hash prevents collisions. It can't.", "Every hash, however clever, eventually collides."],
           bet=["I bet a collision happens before the table is even full.", "{n} keys, {m} buckets. A collision is guaranteed."],
           wow=["What happens when two keys want the same bucket?", "Bucket's taken. Now what?"]),
      [["We hash each key into one of {m} buckets.", "Each key gets a bucket number from the hash."],
       ["With {n} keys and {m} buckets, some bucket must take two. That's the pigeonhole principle.", "More keys than buckets means a shared bucket, guaranteed."],
       ["So when a bucket is taken, chain the new key after the old one.", "Collision? Link the new key onto the chain."],
       ["Lookups check a short chain instead of the whole table.", "Finding a key means walking one short chain."]],
      [["And collisions come early: like the birthday paradox, a crowded table collides long before it's full.", "Many people expect no collisions until the table is full. They start much sooner."]],
      ["So the next time a hash collides, remember:", "That's why every hash table plans for collisions:"],
      "Part two: open addressing, where colliding keys go next door instead.",
      "Quick check: 11 keys, 10 buckets: is a collision guaranteed? Comment.")

topic("hash_resize", "data structures", "buckets", ["Load Factor", "When a Table Gets Crowded"],
      ["double the buckets, rehash everything", "keeping chains short"],
      lambda r: _d_hash(r, 4, 7, resize=True),
      dict(q=["Why do hash tables suddenly double in size?", "What does a hash table do when it gets crowded?"],
           wrong=["You'd think resizing is wasted work. It's what keeps lookups fast.", "Most people never notice their dictionaries doing this."],
           bet=["I bet doubling the table makes every chain shorter.", "I bet doubling the buckets cuts the load factor in half."],
           wow=["Too many keys, too few buckets. Watch everything move.", "Too many keys per bucket? The table doubles itself."]),
      [["Keys pour into four buckets, and the chains grow.", "Four buckets fill up fast."],
       ["The load factor, keys per bucket, keeps climbing.", "Keys divided by buckets: the load factor goes up."],
       ["Past a limit, the table doubles and every key is rehashed.", "So the table doubles, and every key gets a new bucket."],
       ["Chains shrink back, and lookups are quick again.", "The chains are short again."]],
      [["Resizing is expensive once, but spread over all inserts it's cheap: amortised constant time.", "The mistake is growing by one bucket at a time. Always multiply."]],
      ["So the next time your program pauses for a moment, remember:", "That's why tables grow in jumps:"],
      "Part two: amortised cost, and why doubling is the magic number.",
      "Quick check: after doubling to {m2} buckets, what's the load factor for {n} keys? Comment.")

topic("hash_lookup", "data structures", "buckets", ["Finding a Key", "Lookup in a Hash Table"],
      ["jump straight to the bucket", "only the chain gets searched"],
      lambda r: _d_hash(r, 5, 8, find=True),
      dict(q=["How many comparisons to find {find} in a hash table?", "Why is hash lookup basically free?"],
           wrong=["You'd think you compare against every key. Only a couple.", "Most people picture a full search. It's a jump."],
           bet=["I bet we find {find} in two comparisons or fewer.", "I bet lookup never scans the whole table."],
           wow=["How many keys do we check to find {find}?", "Finding {find} never means searching the whole table."]),
      [["First, insert the keys. Each one hashes to a bucket.", "Fill the table: hash, bucket, insert."],
       ["?Some buckets end up with chains.", "?Collisions build short chains."],
       ["To find {find}, hash it again. Same key, same bucket.", "Lookup hashes {find} the same way, and jumps to that bucket."],
       ["Then only that short chain is compared.", "We only compare within that one chain."]],
      [["A lookup that fails is the worst case: you walk the whole chain before you know.", "Mutating a key after inserting it is the classic bug: its hash changes and it's lost."]],
      ["So the next time you look something up, remember:", "That's why lookup barely depends on size:"],
      "Part two: deleting keys without breaking the chains.",
      "Quick check: what's the worst case lookup if every key collides? Comment.")


def _grid_graph(r):
    ids = list("ABCDEFGH")
    pos = {"A": (8, 20), "B": (40, 8), "C": (40, 45), "D": (72, 20), "E": (72, 60), "F": (95, 40), "G": (20, 85), "H": (60, 92)}
    edges = ["A-B", "A-C", "B-D", "C-D", "C-E", "D-F", "E-F", "A-G", "G-H", "H-E"]
    keep = r.sample(edges, 8) if r.random() < .5 else edges
    nodes = [{"id": i, "x": pos[i][0], "y": pos[i][1]} for i in ids]
    return nodes, keep


def _d_graph(algo):
    def f(r):
        nodes, edges = _grid_graph(r)
        start, tgt = "A", r.choice(["F", "H", "E"])
        return {"nodes": nodes, "edges": edges, "algo": algo, "start": start, "target": tgt if algo == "bfs" else None}, dict(start=start, target=tgt)
    return f


topic("bfs", "data structures", "graph_walk", ["Breadth-First Search", "Ring by Ring"],
      ["nearest first, always", "the queue decides"],
      _d_graph("bfs"),
      dict(q=["How does a map app find the route with the fewest stops?", "How do you find the fewest hops from {start} to {target}?"],
           wrong=["Most people follow one road to the end. Not the shortest way.", "Diving down one route first misses the short ones."],
           bet=["I bet our first path to {target} is the shortest.", "The first path found is the shortest. Guaranteed."],
           wow=["Why does this search always find the fewest hops first?", "Starting at {start}, every ring of neighbours gets searched in order."]),
      [["Start at {start} and put it in a queue.", "Begin at {start}. The queue holds just it."],
       ["Visit the front of the queue, and add its unvisited neighbours to the back.", "Take the first node out, push its new neighbours to the back."],
       ["So every node one hop away is visited before anything two hops away.", "Everything one step away comes before anything two steps away."],
       ["?The queue is what keeps the rings in order.", "?First in, first out keeps the ripple even."],
       ["When we reach {target}, the path we used has the fewest hops.", "Reaching {target}, we trace back the shortest route."]],
      [["The common bug: marking nodes visited when you pop them, not when you push. Then nodes get queued twice.", "Mark a node as seen when it enters the queue, or you'll visit it twice."]],
      ["So the next time your map finds the fewest stops, remember:", "That's what the queue buys you:"],
      "Part two: depth-first search, the same idea with a stack.",
      "Quick check: does BFS find the shortest path when roads have different lengths? Comment.")

topic("dfs", "data structures", "graph_walk", ["Depth-First Search", "Go Deep, Then Back Up"],
      ["a maze-solver's instinct", "the stack remembers the way back"],
      lambda r: (lambda nodes, edges: ({"nodes": nodes, "edges": edges, "algo": "dfs", "start": "A"}, dict(start="A")))(*_grid_graph(r)),
      dict(q=["How do you explore a maze without getting lost?", "What does a computer do at a dead end?"],
           wrong=["You'd think you need a map of the maze. You don't.", "People think backtracking is a failure. It's the algorithm."],
           bet=["I bet one rule visits every room: go deep, then back up.", "Keep going until you can't. Then step back."],
           wow=["Why does this search always dive deep before going wide?", "Deep first, questions later."]),
      [["Start at {start} and pick the first unvisited neighbour.", "From {start}, go to any new neighbour."],
       ["Keep going deeper, always to somewhere new.", "Keep diving as long as there's somewhere new."],
       ["At a dead end, back up to the last place with an unexplored door.", "Stuck? Back up until there's a door you haven't tried."],
       ["The stack holds the path back, and every node gets visited.", "The stack remembers the way out. Everything gets explored."]],
      [["The classic mistake: forgetting to mark nodes visited, and walking in circles forever.", "Without a visited set, a single loop traps the search forever."]],
      ["So the next time you're stuck in a maze, remember:", "That's how backtracking works:"],
      "Part two: using this to detect cycles.",
      "Quick check: does DFS always find the shortest path? Comment.")


def _d_dij(r):
    nodes = [{"id": "S", "x": 5, "y": 50}, {"id": "A", "x": 35, "y": 12}, {"id": "B", "x": 35, "y": 88}, {"id": "C", "x": 68, "y": 30}, {"id": "D", "x": 68, "y": 75}, {"id": "T", "x": 95, "y": 50}]
    w = [r.randint(1, 6) for _ in range(8)]
    edges = [["S", "A", w[0] + 2], ["S", "B", w[1]], ["B", "A", w[2]], ["A", "C", w[3]], ["B", "D", w[4] + 2], ["C", "D", w[5]], ["C", "T", w[6] + 1], ["D", "T", w[7]]]
    return {"nodes": nodes, "edges": edges, "algo": "dijkstra", "start": "S", "target": "T"}, dict(start="S", target="T")


topic("dijkstra", "data structures", "graph_walk", ["Dijkstra's Algorithm", "The Shortest Road"],
      ["always settle the closest", "weights change everything"],
      _d_dij,
      dict(q=["How does a map app find the shortest drive, not fewest turns?", "Fewest roads or shortest distance: which one does your GPS want?"],
           wrong=["Most people pick the road with the fewest stops. Wrong move.", "You'd think the direct route wins. Here, it doesn't."],
           bet=["I bet the shortest route isn't the one with the fewest roads.", "I bet the path with more stops wins."],
           wow=["Every road has a length. Watch the distances settle.", "Every distance starts at infinity. Then the numbers drop."]),
      [["Every node starts at infinity, except the start at zero.", "Distance to {start} is zero. Everything else: unknown."],
       ["Always settle the closest node you haven't settled yet.", "Pick the closest unsettled node. Its distance is now final."],
       ["From it, check each road: if it gives a shorter distance, update it.", "Then relax its roads: a shorter way in? Write it down."],
       ["?Numbers only ever go down, never up.", "?Every update is an improvement."],
       ["When {target} is settled, follow the best roads back. That's the shortest route.", "{target} settles, and the green path is the shortest drive."]],
      [["The catch: negative road lengths break it. Settled nodes might not be final anymore.", "The mistake is using a plain queue. You need the closest node first, so use a priority queue."]],
      ["So the next time your GPS reroutes you, remember:", "That's the idea behind every route planner:"],
      "Part two: A star, Dijkstra with a sense of direction.",
      "Quick check: does Dijkstra work with negative edges? Comment.")

topic("topo_sort", "data structures", "graph_walk", ["Topological Sort", "What Comes First?"],
      ["order things that depend on each other", "no arrow points backwards"],
      lambda r: r.choice([
          ({"directed": True, "nodes": ["shop", "chop", "boil", "cook", "eat", "wash"], "edges": [["shop", "chop"], ["shop", "boil"], ["chop", "cook"], ["boil", "cook"], ["cook", "eat"], ["eat", "wash"]], "algo": "topo"}, dict(thing="a recipe")),
          ({"directed": True, "nodes": ["math", "code", "algo", "ml", "deep", "proj"], "edges": [["math", "algo"], ["code", "algo"], ["math", "ml"], ["algo", "ml"], ["ml", "deep"], ["deep", "proj"], ["code", "proj"]], "algo": "topo"}, dict(thing="a course plan"))]),
      dict(q=["How do you order tasks when some depend on others?", "Which task do you do first when everything depends on something?"],
           wrong=["You'd think you need to try every order. You don't.", "Most people plan backwards from the goal. There's an easier way."],
           bet=["I bet one simple rule orders {thing} perfectly.", "Pick anything with nothing left before it. Repeat."],
           wow=["Every number here counts the arrows still pointing in.", "When does a task become free? When its count hits zero."]),
      [["Each number is how many things must happen before that task.", "Count the arrows pointing into each task."],
       ["Anything at zero can happen now. Do it.", "A zero means it's free. Take it."],
       ["Doing it removes its arrows, so other counts drop.", "Remove its outgoing arrows: other tasks get closer to free."],
       ["Keep going, and every arrow points forward in the final order.", "At the end, every dependency comes before what needs it."]],
      [["If you ever get stuck with no zeros left, there's a cycle, and no valid order exists.", "Build tools use this exact algorithm, and a cycle is the error they report."]],
      ["So the next time you plan {thing}, remember:", "That's how build systems decide what runs first:"],
      "Part two: finding cycles in dependency graphs.",
      "Quick check: can a graph with a cycle have a topological order? Comment.")

topic("bfs_friends", "data structures", "graph_walk", ["Degrees of Separation", "Friends of Friends"],
      ["how far is anyone?", "breadth-first, socially"],
      lambda r: ({"nodes": ["you", "ana", "ben", "cai", "dev", "eli", "fay"], "edges": [["you", "ana"], ["you", "ben"], ["ana", "cai"], ["ben", "cai"], ["cai", "dev"], ["ben", "eli"], ["dev", "fay"], ["eli", "fay"]], "algo": "bfs", "start": "you", "target": r.choice(["fay", "dev"])}, dict(target="fay")),
      dict(q=["How many handshakes away from you is a total stranger?", "How does a network count degrees of separation?"],
           wrong=["You'd think strangers are far away. Usually it's a few hops.", "Most people overestimate the distance."],
           bet=["I bet the stranger is closer than you think.", "How many hops between two friends? Count with me."],
           wow=["Your friends light up first, then their friends. Every time.", "Why does this search always reach close friends first?"]),
      [["Start with you. Your friends are one hop away.", "Ring one: your direct friends."],
       ["Their friends, not yet seen, are two hops away.", "Ring two: friends of friends."],
       ["The queue makes sure we finish each ring before the next.", "Finish one ring before starting the next."],
       ["The first time we reach the target, we've found the fewest hops.", "And the first time we hit our target, that's the shortest chain."]],
      [["Count people once: a friend you share with someone else is still just one person.", "Without a visited set, mutual friends get counted again and again."]],
      ["So the next time someone says it's a small world, remember:", "That's how networks measure distance:"],
      "Part two: why most chains are six hops or fewer.",
      "Quick check: if everyone has 100 friends, how many people are two hops away, at most? Comment.")

# ---------- linear algebra
def _d_lin(mats, show=("det",), vec=None):
    def f(r):
        m = r.choice(mats)
        v = {"matrix": m, "show": list(show)}
        if vec:
            v["vector"] = r.choice(vec)
        return v, dict(a=_num(m[0][0]), b=_num(m[0][1]), c=_num(m[1][0]), d=_num(m[1][1]), det=_num(_det(m)))
    return f


topic("matrix_transform", "linear algebra", "linmap", ["What a Matrix Does", "Matrices Move Space"],
      ["watch where î and ĵ land", "two columns, one transformation"],
      _d_lin([[[2, 1], [0, 1]], [[1, -1], [1, 2]], [[2, 0], [1, 1]]], show=(), vec=[[1, 1], [2, 1], [1, 2]]),
      dict(q=["What does a matrix actually do?", "Why are matrices written as two columns?"],
           wrong=["People think a matrix is a table of numbers. It's motion.", "Most people memorise the multiplication rule and never see this."],
           bet=["I bet you can read any matrix just from its columns.", "Two arrows tell you everything. Watch."],
           wow=["What does a matrix actually do to the whole plane?", "Every line of the plane moves at once."]),
      [["Start with the plane and two arrows: i hat and j hat.", "Here's the grid, with i hat in green and j hat in coral."],
       ["The first column says where i hat lands.", "Column one is i hat's new home."],
       ["The second column says where j hat lands.", "Column two is where j hat goes."],
       ["Everything else follows, and grid lines stay straight and evenly spaced.", "The rest of the grid comes along, lines staying parallel."],
       ["?Any vector just follows its recipe of i hat and j hat.", "?A vector moves by the same mix of the new arrows."]],
      [["The common slip is reading rows instead of columns. Columns are where the arrows land.", "Multiplying the matrix by a vector is just scaling those two columns and adding."]],
      ["So the next time you see a matrix, remember:", "That's what those four numbers mean:"],
      "Part two: multiplying two matrices is doing one motion after another.",
      "Quick check: where does i hat land under the matrix 0, minus 1, 1, 0? Comment.")

topic("shear", "linear algebra", "linmap", ["Shear", "Sliding the Plane"],
      ["one arrow stays, one slides", "area never changes"],
      _d_lin([[[1, 1], [0, 1]], [[1, 2], [0, 1]], [[1, 0], [1, 1]]], show=("det",)),
      dict(q=["Can you slant a square without changing its area?", "What does a shear do to area?"],
           wrong=["It looks like the area grows. It doesn't change at all.", "You'd think the slanted shape is bigger. Same area."],
           bet=["I bet the slanted square has exactly the same area.", "I bet this slanted shape still has area one."],
           wow=["Why does a shear never change area?", "Push the top of a deck: the area never changes."]),
      [["In a shear, one basis arrow stays put.", "One arrow doesn't move at all."],
       ["The other slides along, parallel to it.", "The other one slides sideways."],
       ["Every grid line tilts, like pushing a deck of cards.", "The whole grid leans."],
       ["The unit square becomes a parallelogram with the same base and height, so area stays one. The determinant is {det}.", "Same base, same height, same area. Determinant: {det}."]],
      [["Shears are how fonts make italics, and how image tools skew a picture.", "Two shears and a scale can build any rotation, which is how old graphics chips rotated images."]],
      ["So the next time you see italic text, remember:", "That's why a lean doesn't change size:"],
      "Part two: three shears that make a rotation.",
      "Quick check: what's the determinant of any shear? Comment.")

topic("rotation_matrix", "linear algebra", "linmap", ["Rotation Matrix", "Turning the Plane"],
      ["cos and sin in the columns", "a quarter turn, in four numbers"],
      lambda r: (lambda t: ({"matrix": [[round(math.cos(t), 3), round(-math.sin(t), 3)], [round(math.sin(t), 3), round(math.cos(t), 3)]], "show": ["det"], "vector": [2, 1]}, dict(deg=round(math.degrees(t)))))(r.choice([math.pi / 2, math.pi / 4, math.pi / 3])),
      dict(q=["How do you rotate the whole plane with four numbers?", "Where do cos and sin come from in a rotation matrix?"],
           wrong=["People think you must memorise the rotation matrix. You don't.", "Never memorise the rotation matrix again."],
           bet=["I bet you can rebuild the rotation matrix from one picture.", "I bet two arrows are enough to write the whole formula."],
           wow=["The whole grid turns {deg} degrees.", "Why does a rotated grid always stay square?"]),
      [["Rotate by {deg} degrees. Where does i hat go?", "Turn {deg} degrees and follow i hat."],
       ["It lands at cos theta, sin theta: that's the first column.", "Cos and sin of the angle: the first column."],
       ["j hat turns too, to minus sin, cos: the second column.", "j hat ends at minus sin, cos."],
       ["Lengths and angles are kept, so the area doesn't change.", "Nothing stretches, so the determinant is one."]],
      [["The usual sign mistake: the minus belongs on the sine in the top right, for counterclockwise turns.", "Two rotations in a row add their angles, which is where the angle addition formulas come from."]],
      ["So the next time you rotate an image, remember:", "That's where the rotation formula comes from:"],
      "Part two: why rotating twice adds the angles.",
      "Quick check: what matrix rotates by 180 degrees? Comment.")

topic("determinant", "linear algebra", "linmap", ["The Determinant", "How Much Area Grows"],
      ["it's a scale factor for area", "watch the unit square"],
      _d_lin([[[2, 1], [1, 2]], [[3, 1], [0, 2]], [[2, 0], [0, 1.5]], [[1.5, 0.5], [0.5, 1.5]]], show=("det",)),
      dict(q=["What does the determinant actually measure?", "Why is the determinant a times d minus b times c?"],
           wrong=["Most people learn ad minus bc as a rule. It's an area.", "People think it's just a number to compute. It's a scale factor."],
           bet=["I bet the determinant is just how much the square grows.", "I bet one square tells you the whole determinant."],
           wow=["What is a determinant, really? The new area of one square.", "Can a square of area one become area {det}?"]),
      [["Shade the unit square, area one.", "Look at the little square made by i hat and j hat."],
       ["Apply the matrix, and the square becomes a parallelogram.", "Under the matrix, it turns into a parallelogram."],
       ["Its area is the determinant: here, {det}.", "That parallelogram has area {det}. That's the determinant."],
       ["Every shape in the plane scales by that same factor.", "Any region, not just the square, grows by {det}."]],
      [["Multiply two matrices and their determinants multiply too, because the area scalings stack.", "A determinant of zero means the square is crushed flat."]],
      ["So the next time you compute a determinant, remember:", "That's what those four numbers are hiding:"],
      "Part two: negative determinants, and space flipping over.",
      "Quick check: determinant of 2, 0, 0, 3? Comment.")

topic("negative_det", "linear algebra", "linmap", ["Negative Determinant", "Flipping Space Over"],
      ["orientation reverses", "i hat and ĵ swap sides"],
      _d_lin([[[0, 1], [1, 0]], [[-1, 0], [0, 1]], [[1, 2], [2, 1]]], show=("det",)),
      dict(q=["What does a negative determinant mean?", "Can an area be negative?"],
           wrong=["You'd think negative area is nonsense. It means space got flipped.", "People think the minus sign is an error. It's information."],
           bet=["I bet you'll see the plane flip like a pancake.", "I bet a negative determinant flips the plane over."],
           wow=["Why do the green and coral arrows trade places?", "What does a negative determinant actually do?"]),
      [["Normally j hat is counterclockwise from i hat.", "Start: coral sits counterclockwise from green."],
       ["After this matrix, j hat ends up clockwise from i hat.", "After the transform, the order is reversed."],
       ["The plane has been flipped, like a mirror image.", "Space got flipped over, like turning a page."],
       ["The size of the area change is still there; the minus sign records the flip. Determinant: {det}.", "The determinant is {det}: the area factor, with a sign for the flip."]],
      [["The mistake is taking the absolute value too early: the sign is what tells you about mirrors.", "Two flips in a row give a positive determinant again."]],
      ["So the next time you see a negative determinant, remember:", "That's what the sign means:"],
      "Part two: what happens when the determinant hits zero.",
      "Quick check: determinant of a mirror across the y axis? Comment.")

topic("singular_matrix", "linear algebra", "linmap", ["Determinant Zero", "Squashing the Plane"],
      ["everything lands on one line", "why you can't undo it"],
      _d_lin([[[1, 2], [0.5, 1]], [[2, 1], [2, 1]], [[1, -1], [-1, 1]]], show=("det",)),
      dict(q=["Why can't some matrices be inverted?", "What does a determinant of zero look like?"],
           wrong=["People think zero determinant is a special case. A dimension vanishes.", "You'd think you can always undo a matrix. Not this one."],
           bet=["I bet the whole plane ends up on one line.", "Two dimensions in, one dimension out. Watch."],
           wow=["Can a matrix crush the entire plane onto one line?", "What happens when the determinant hits zero?"]),
      [["Look where the arrows land: both on the same line.", "i hat and j hat land on the same line."],
       ["So every vector, a mix of the two, lands on that line too.", "Any combination of them stays on that line."],
       ["The square is crushed to zero area. Determinant zero.", "Area becomes zero. That's determinant zero."],
       ["Many points land on the same spot, so there's no way back. No inverse.", "You can't unsquash it: too many points collide."]],
      [["This is why a system of equations with determinant zero has no unique solution.", "The common error: dividing by the determinant without checking it's not zero."]],
      ["So the next time a matrix has no inverse, remember:", "That's why zero is special:"],
      "Part two: rank, and how many dimensions survive.",
      "Quick check: are the columns 1, 2 and 2, 4 independent? Comment.")

topic("eigenvectors", "linear algebra", "linmap", ["Eigenvectors", "The Lines That Stay Put"],
      ["only stretched, never turned", "λ is the stretch"],
      _d_lin([[[3, 1], [0, 2]], [[2, 1], [1, 2]], [[1, 1], [0, 2]]], show=("eigen",)),
      dict(q=["Which directions does a matrix leave alone?", "What's so special about an eigenvector?"],
           wrong=["People think eigenvectors are abstract. They're lines that don't turn.", "You'd guess every vector gets knocked off its line. Not these."],
           bet=["I bet some lines survive this transformation untouched.", "Most vectors turn. A few just stretch. Watch."],
           wow=["The grid shears and stretches, except along two lines.", "Which lines does this matrix never turn?"]),
      [["Apply the matrix, and most vectors get knocked off their line.", "Most arrows rotate away from where they pointed."],
       ["But some directions only stretch: these are the eigenvectors.", "A few directions only get longer or shorter."],
       ["The stretch factor along each one is its eigenvalue.", "How much they stretch is the eigenvalue, lambda."],
       ["Along those lines, the matrix is just multiplication by a number.", "On those lines, a whole matrix acts like a single number."]],
      [["Pure rotations have no real eigenvectors: every line turns.", "A common mix-up: the eigenvector is the direction, not one fixed arrow. Any multiple works."]],
      ["So the next time someone says eigenvector, remember:", "That's why eigenvectors matter:"],
      "Part two: using eigenvectors to make a matrix diagonal.",
      "Quick check: eigenvalues of the matrix 2, 0, 0, 3? Comment.")

topic("matrix_compose", "linear algebra", "linmap", ["Matrix Multiplication", "One Motion, Then Another"],
      ["order matters", "the product is the combined motion"],
      lambda r: (lambda pair: ({"matrices": pair, "show": ["det"]}, {}))(r.choice([[[[0, -1], [1, 0]], [[1, 1], [0, 1]]], [[[1, 1], [0, 1]], [[0, -1], [1, 0]]], [[[2, 0], [0, 1]], [[0, -1], [1, 0]]]])),
      dict(q=["Why doesn't A times B equal B times A?", "What does multiplying two matrices actually mean?"],
           wrong=["People think matrix multiplication is weird. It's two motions in a row.", "You'd expect the order not to matter. It does."],
           bet=["I bet swapping the order gives a different result.", "I bet rotate-then-shear isn't shear-then-rotate."],
           wow=["Why is a matrix product two motions at once?", "Does the order of two matrix moves matter?"]),
      [["First apply one matrix to the plane.", "Do the first transformation."],
       ["Then apply the second one to the result.", "Now apply the second to what's already moved."],
       ["The product matrix does both in one step: its columns are where the arrows end up.", "The product is just where i hat and j hat finally land."],
       ["Read right to left: the matrix on the right happens first.", "Right to left, like function composition."]],
      [["The classic mistake: multiplying in reading order. The rightmost matrix acts first.", "Determinants multiply, so the area changes stack up."]],
      ["So the next time you multiply matrices, remember:", "That's why order matters:"],
      "Part two: the inverse, the motion that undoes it.",
      "Quick check: is rotating 90 degrees twice the same as rotating 180? Comment.")

# ---------- calculus
topic("derivative", "calculus", "fn_plot", ["The Derivative", "Slope at a Point"],
      ["the steepness right here", "a tangent line that slides"],
      lambda r: (lambda fn, at: ({"fn": fn, "x": [-2.5, 2.5], "mode": "tangent", "at": at, "label": f"f(x) = {fn.replace('^3', '³').replace('^2', '²')}"}, {}))(*r.choice([("x^3 - 3x", [-2, -1.5, -1, -.5, 0, .5, 1, 1.5, 2]), ("x^2", [-2, -1.5, -1, -.5, 0, .5, 1, 1.5, 2])])),
      dict(q=["What is a derivative, really?", "How steep is a curve at a single point?"],
           wrong=["People think a derivative is a formula. It's a slope you see.", "You'd think slope needs two points. One is enough, in the limit."],
           bet=["I bet you can read the derivative right off this picture.", "I bet one sliding line shows you the whole derivative."],
           wow=["What is a derivative, really? A slope you can see.", "Why does the slope keep changing along this curve?"]),
      [["At each point, draw the line that just touches the curve.", "Place a line that kisses the curve at one point."],
       ["Its slope is the derivative at that point.", "The steepness of that line is the derivative."],
       ["Where the curve climbs, the slope is positive. Where it falls, negative.", "Uphill, positive slope. Downhill, negative."],
       ["At a peak or a valley, the tangent goes flat: slope zero.", "At the top of a hill, it's flat for an instant: zero."]],
      [["That's why setting the derivative to zero finds maximums and minimums.", "The mistake: assuming slope zero means a maximum. It might be a minimum, or neither."]],
      ["So the next time you hear 'rate of change', remember:", "That's all a derivative is:"],
      "Part two: where the tangent line comes from, the limit.",
      "Quick check: slope of x squared at x equals 3? Comment.")

topic("integral_area", "calculus", "fn_plot", ["The Integral", "Area by Rectangles"],
      ["thinner and thinner rectangles", "the limit of a sum"],
      lambda r: (lambda fn, a, b: ({"fn": fn, "x": [0, b], "mode": "area", "from": a, "to": b, "ns": [2, 4, 8, 16, 32]}, {}))(*r.choice([("x^2", 0, 2), ("x^2", 0, 3), ("sqrt(x)", 0, 4)])),
      dict(q=["How do you find the area under a curve?", "What does an integral actually add up?"],
           wrong=["People think integrals are anti-derivatives first. They're sums of rectangles.", "You'd think rectangles can't measure a curve. In the limit, they can."],
           bet=["I bet rectangles can measure a curve exactly.", "I bet thin enough rectangles make the error vanish."],
           wow=["Two rectangles, then four, then eight, then thirty two.", "How can rectangles measure the area under a curve?"]),
      [["Cover the area with a few rectangles. It's a rough estimate.", "Start with two fat rectangles: rough."],
       ["Use more, thinner rectangles, and the estimate improves.", "Double them, and the gaps shrink."],
       ["Keep doubling, and the sum settles toward one number.", "The sum keeps creeping toward a fixed value."],
       ["In the limit of infinitely thin rectangles, that number is the integral.", "Infinitely thin: that's the integral, the exact area."]],
      [["The fundamental theorem says you can get this exact number from an antiderivative, no rectangles needed.", "Watch the sign: area below the axis counts as negative."]],
      ["So the next time you see an integral sign, remember:", "That's what the long S means, a sum:"],
      "Part two: why the derivative of the area is the curve itself.",
      "Quick check: area under y equals 1 from 0 to 5? Comment.")

topic("limit_secant", "calculus", "fn_plot", ["From Secant to Tangent", "The Limit, Visually"],
      ["shrink h toward zero", "rise over run, run → 0"],
      lambda r: (lambda x0: ({"fn": "x^2", "x": [-.5, 3.5], "mode": "secant", "x0": x0, "hs": [2, 1.5, 1, .5, .25, .1, .01]}, dict(x0=x0, d=2 * x0)))(r.choice([1, 1, 1.5])),
      dict(q=["How do you get a slope from just one point?", "What does 'h goes to zero' actually look like?"],
           wrong=["You'd think a slope needs two points. Slide them together.", "People think the limit is a trick. It's just zooming in."],
           bet=["I bet the slope settles on exactly {d}.", "I bet this slope lands on exactly {d}."]
           , wow=["Two points, then closer, then closer still.", "What happens when two points on a curve become one?"]),
      [["Take two points on the curve and draw the line through them.", "Join two points with a line."],
       ["Its slope is rise over run, with run equal to h.", "That's the secant: rise over run, run equals h."],
       ["Now slide the second point closer: h shrinks.", "Shrink h, pulling the points together."],
       ["As h goes to zero, the slope settles on {d}. That's the derivative.", "In the limit, the secant becomes the tangent, slope {d}."]],
      [["The mistake is plugging in h equals zero directly: zero over zero. You need the limit.", "For x squared, the secant slope is 2x plus h, so you can watch the h disappear."]],
      ["So the next time someone writes 'limit as h goes to zero', remember:", "That's the definition of the derivative:"],
      "Part two: the same limit for e to the x.",
      "Quick check: slope of x squared at x equals 4? Comment.")

topic("newton_method", "calculus", "fn_plot", ["Newton's Method", "Square Roots by Tangents"],
      ["follow the tangent to zero", "digits double every step"],
      lambda r: (lambda k: ({"fn": f"x^2 - {k}", "x": [0, 4], "mode": "newton", "x0": 3.5, "iters": 4, "label": f"f(x) = x² − {k}"}, dict(k=k, root=round(math.sqrt(k), 6))))(r.choice([2, 3, 5])),
      dict(q=["How does a calculator find the square root of {k}?", "How do you solve an equation by sliding down tangent lines?"],
           wrong=["People think calculators store square roots. They compute them, fast.", "You'd think it guesses digit by digit. Way faster than that."],
           bet=["I bet four steps give six correct digits.", "I bet each step roughly doubles the correct digits."],
           wow=["Draw a tangent, slide to zero, repeat.", "How do a few tangent lines find a root this fast?"]),
      [["We want the x where x squared minus {k} is zero.", "Root of {k} is where this curve crosses zero."],
       ["Start with a guess and draw the tangent line there.", "From a guess, draw the tangent."],
       ["Follow the tangent down to where it hits zero. That's the next guess.", "Where the tangent hits the axis is the new guess."],
       ["Repeat, and the correct digits roughly double each time: {root}.", "A few steps later: {root}, to six places."]],
      [["Start too close to a flat spot and the tangent shoots off to nowhere. The starting guess matters.", "The formula is x minus f over f prime. Forgetting the minus sends you the wrong way."]],
      ["So the next time you press the square root key, remember:", "That's how computers solve equations:"],
      "Part two: when Newton's method fails spectacularly.",
      "Quick check: one Newton step for root 2 starting from 1? Comment.")

topic("exp_derivative", "calculus", "fn_plot", ["e to the x", "Its Own Derivative"],
      ["slope equals height", "why e is special"],
      lambda r: ({"fn": "exp(x)", "x": [-2, 2], "y": [-.5, 7.5], "mode": "tangent", "at": [-2, -1.5, -1, -.5, 0, .5, 1, 1.5, 2], "label": "f(x) = eˣ"}, {}),
      dict(q=["What makes the number e so special?", "Which function is its own slope?"],
           wrong=["People think e is a random number. Its slope equals its height.", "You'd guess two to the x works the same. Not quite."],
           bet=["I bet the slope here always equals the height.", "I bet the slope and the height are the same number."],
           wow=["Why does e to the x equal its own slope?", "This curve's steepness always equals its own height."]),
      [["At every point, compare the height of the curve with its slope.", "Check the height, then the tangent's slope."],
       ["At zero, the height is one, and so is the slope.", "At x equals zero: height one, slope one."],
       ["Further right, both grow together, always equal.", "Higher up, steeper, by exactly the same amount."],
       ["That's why e to the x is its own derivative.", "It's the function that is its own rate of change."]],
      [["That's why e shows up in growth: anything growing in proportion to its size follows e to the x.", "Two to the x has slope about 0.69 times its height. Only e gives exactly one."]],
      ["So the next time you see e, remember:", "That's what makes e natural:"],
      "Part two: compound interest and where e comes from.",
      "Quick check: slope of e to the x at x equals 0? Comment.")

topic("sine_wave", "calculus", "circle_fn", ["Where Sine Comes From", "A Circle, Unrolled"],
      ["height on the circle, traced out", "the wave is a walk around"],
      lambda r: ({"angles": r.choice([[0, "pi/4", "pi/2", "3pi/4", "pi", "5pi/4", "3pi/2", "7pi/4", "2pi"], [0, "pi/3", "2pi/3", "pi", "4pi/3", "5pi/3", "2pi"]]), "wave": True}, {}),
      dict(q=["Where does the sine wave come from?", "Why does sine go up and down forever?"],
           wrong=["People think sine needs triangles. It's a point's height on a circle.", "You'd think waves and circles are unrelated. Same thing."],
           bet=["I bet the sine wave is just a circle in disguise.", "I bet a circle can draw a perfect wave."],
           wow=["Where does the sine wave actually come from?", "How does a circle unroll into a wave?"]),
      [["A point walks around a circle of radius one.", "Start a point at angle zero on the unit circle."],
       ["Its height above the centre is sine of the angle.", "The coral line, its height, is sine theta."],
       ["Plot that height against the angle, and the wave appears.", "Record the height as you go, and you draw a wave."],
       ["After one full turn, two pi, the wave repeats.", "One lap is two pi. Then it all starts over."]],
      [["The horizontal shadow, the green line, is cosine: the same wave, a quarter turn behind.", "Common slip: degrees versus radians. A full turn is 2 pi, not 360, in the formula."]],
      ["So the next time you see a wave, remember:", "That's why sine and circles go together:"],
      "Part two: cosine, the wave's shadow.",
      "Quick check: sine of pi over 2? Comment.")

topic("radians", "calculus", "circle_fn", ["Radians", "Measuring Angles by Arc"],
      ["one radian = one radius of arc", "why π shows up"],
      lambda r: ({"angles": [0, 1, 2, 3, "pi"]}, {}),
      dict(q=["What is a radian, really?", "Why do mathematicians measure angles with pi?"],
           wrong=["People think radians are weird degrees. They measure arc length.", "You'd think 360 degrees is natural. It's arbitrary."],
           bet=["I bet half a circle is a little over three radians.", "Count the radii around half a circle: about 3.14."],
           wow=["Why is a full circle two pi radians?", "One, two, three radians, and a bit more to the halfway point."]),
      [["Take the radius and lay it along the circle's edge.", "Bend the radius around the circle."],
       ["The angle it covers is one radian, about 57 degrees.", "That angle is one radian: about 57 degrees."],
       ["Two radii, two radians. Three, three radians.", "Keep laying radii: two, three."],
       ["Half a circle takes pi radii, about 3.14. So 180 degrees is pi.", "Halfway around is pi radians."]],
      [["That's why sine of x is close to x for small angles, but only in radians.", "Calculators in degree mode are the most common way to get these wrong."]],
      ["So the next time you see pi in an angle, remember:", "That's why angles come in pi:"],
      "Part two: why the derivative of sine is cosine only in radians.",
      "Quick check: how many radians in a full turn? Comment.")

topic("euler_identity", "calculus", "circle_fn", ["Euler's Identity", "Rotate by π"],
      ["e^{iθ} walks the unit circle", "the most famous equation, visually"],
      lambda r: ({"angles": r.choice([[0, "pi/4", "pi/2", "3pi/4", "pi"], [0, "pi/6", "pi/3", "pi/2", "2pi/3", "5pi/6", "pi"]]), "formula": "euler", "labels": "complex"}, {}),
      dict(q=["Why does e to the i pi equal minus one?", "What does it mean to raise e to an imaginary power?"],
           wrong=["People think e to the i pi is mystical. It's rotation.", "You'd think imaginary exponents make no sense. They make circles."],
           bet=["I bet a half turn explains e to the i pi.", "I bet turning by pi lands you on minus one."],
           wow=["Why is e to the i theta just a turning point?", "Rotate halfway around the circle. Where do you land?"]),
      [["e to the i theta is the point at angle theta on the unit circle.", "Think of e to the i theta as a point on the unit circle."],
       ["Its horizontal part is cos theta, its vertical part is sin theta.", "Green is cosine, the real part; coral is sine, the imaginary part."],
       ["Increase theta, and the point walks around the circle.", "As theta grows, the point turns."],
       ["At theta equals pi, it's halfway round: exactly minus one.", "Half a turn, pi radians, lands on minus one."]],
      [["Multiplying by e to the i theta rotates any complex number by theta. That's why it shows up in signals and quantum physics.", "The usual confusion is reading e to the i theta as repeated multiplication. Think rotation instead."]],
      ["So the next time you see e to the i pi, remember:", "That's the picture behind the famous equation:"],
      "Part two: why the exponential makes circles, from the derivative.",
      "Quick check: what is e to the i times 2 pi? Comment.")

# ---------- probability
topic("birthday_paradox", "probability", "fn_plot", ["The Birthday Paradox", "23 People"],
      ["chance of a shared birthday", "pairs grow faster than people"],
      lambda r: ({"fn": "1 - exp(-x*(x-1)/730)", "x": [0, 60], "y": [0, 1.05], "mode": "trace", "at": [5, 10, 15, 23, 30, 40, 50], "label": "P(shared birthday)"}, {}),
      dict(q=["How many people for a 50 percent shared-birthday chance?", "23 people in a room. Do two share a birthday?"],
           wrong=["Most people guess around 180. The answer is 23.", "You'd think you need half of 365. Not even close."],
           bet=["I bet 23 people are enough for a coin flip chance.", "Twenty three. That's all it takes. Watch the curve."],
           wow=["Why does a shared birthday get likely so fast?", "Five people, ten, then it takes off."]),
      [["With five people, a shared birthday is unlikely.", "Five people: almost no chance."],
       ["But what matters is pairs, and pairs grow much faster than people.", "The key is pairs. Twenty three people make 253 pairs."],
       ["At 23 people, the chance passes one half.", "At 23, it crosses fifty percent."],
       ["By 50 people, it's almost certain.", "Fifty people: about 97 percent."]],
      [["The mistake is asking about your own birthday. Any pair counts, not just pairs with you.", "This is exactly why hash collisions show up so early."]],
      ["So the next time you're in a room of 23, remember:", "That's why coincidences are so common:"],
      "Part two: the same maths breaking passwords and hash tables.",
      "Quick check: how many pairs in a room of 10 people? Comment.")

# ---------- ml basics
def _d_desc(lr_pick, mom=0.0, iters=12, bowl=None):
    def f(r):
        a, b, rot = bowl or (1, r.choice([5, 6, 7]), r.choice([.35, .5, .7]))
        st = r.choice([[-2.4, 1.3], [2.3, 1.5], [-2.2, -1.4]])
        lr = lr_pick(r, b)
        v = {"a": a, "b": b, "rot": rot, "lr": lr, "start": st, "iters": iters}
        if mom:
            v["momentum"] = mom
        return v, dict(lr=lr)
    return f


topic("gradient_descent", "ml basics", "descent", ["Gradient Descent", "How a Model Learns"],
      ["always step downhill", "follow the slope to the bottom"],
      _d_desc(lambda r, b: round(r.uniform(.1, .14), 2)),
      dict(q=["How does a neural network actually learn?", "How do you find the bottom of a valley blindfolded?"],
           wrong=["People think the model jumps straight to the answer. It shuffles downhill.", "You'd think learning means searching everything. It just follows the slope."],
           bet=["I bet you can find the bottom just by feeling the slope.", "I bet the slope alone finds the bottom of this bowl."],
           wow=["How does a model find the bottom without seeing the map?", "Every single step, the loss drops."]),
      [["The rings are the loss: how wrong the model is. Lower is better.", "Each ring is a level of loss, the error."],
       ["At any point, the gradient points uphill.", "The gradient tells you which way is steepest up."],
       ["So take a small step the other way, downhill.", "Step against it, scaled by the learning rate."],
       ["Repeat, and the loss shrinks toward the bottom.", "Step after step, the loss drops."],
       ["?That's all training is: millions of tiny downhill steps.", "?A neural network does exactly this, in millions of dimensions."]],
      [["The common mistake is a learning rate that's too big: the steps overshoot and bounce.", "Notice it zigzags across the narrow valley. That's why plain gradient descent can be slow."]],
      ["So the next time you hear a model is training, remember:", "That's what learning means for a machine:"],
      "Part two: what happens when the step size is too big.",
      "Quick check: which way does the gradient point, uphill or downhill? Comment.")

topic("learning_rate", "ml basics", "descent", ["Learning Rate Too Big", "Overshoot"],
      ["when every step goes too far", "the zigzag of doom"],
      _d_desc(lambda r, b: round(r.uniform(1.9, 2.05) / b, 3), iters=9),
      dict(q=["What happens if a model takes steps that are too big?", "Why would bigger steps make learning slower?"],
           wrong=["You'd think bigger steps mean faster learning. Watch.", "People crank up the learning rate to train faster. It backfires."],
           bet=["I bet bigger steps make it worse, not better.", "I bet bigger steps make it fail. Same valley."],
           wow=["Why does a bigger step size make learning worse?", "Too big a step, and it never settles."]),
      [["Same bowl, same rule: step against the gradient.", "Exactly the same algorithm, just a bigger learning rate: {lr}."],
       ["But the step is so big it jumps past the bottom of the valley.", "The step flies right over the bottom."],
       ["On the other side, the slope is even steeper, so the next jump is bigger.", "Landing higher up the other wall, it jumps back even harder."],
       ["The loss bounces instead of shrinking. Too big a step, and learning stalls or explodes.", "The loss goes up, not down."]],
      [["The fix: shrink the learning rate, or decay it over time.", "In the steep direction, the safe step is two over the curvature. Above that, it diverges."]],
      ["So the next time training goes haywire, remember:", "That's why step size matters:"],
      "Part two: momentum, which smooths out the zigzag.",
      "Quick check: if loss is going up every step, raise or lower the learning rate? Comment.")

topic("momentum", "ml basics", "descent", ["Momentum", "Rolling, Not Stepping"],
      ["a ball with memory", "smoothing out the zigzag"],
      _d_desc(lambda r, b: .05, mom=.7, iters=14, bowl=(1, 8, .5)),
      dict(q=["How do you get down a long narrow valley quickly?", "Why do optimisers give the point a memory?"],
           wrong=["You'd think following the slope is enough. In narrow valleys, it zigzags.", "People think momentum is about speed. It's about direction."],
           bet=["I bet giving the point memory gets it down faster.", "I bet a little memory makes descent much faster."],
           wow=["Why does adding momentum help descent roll faster?", "Less zigzag, more roll."]),
      [["In a long narrow valley, plain steps zigzag across it.", "This valley is narrow: the slope mostly points across, not along."],
       ["Momentum keeps a running velocity: each step adds to the last one.", "Keep some of the last step's velocity."],
       ["The side-to-side pushes cancel out, and the push along the valley adds up.", "Zigzags cancel. The downhill direction builds up."],
       ["The point rolls down the valley like a ball.", "And it rolls toward the bottom."]],
      [["Too much momentum overshoots the bottom and circles around it.", "Adam, the most popular optimiser, is momentum plus a per-direction step size."]],
      ["So the next time you train with Adam, remember:", "That's why optimisers have memory:"],
      "Part two: Adam, and why each direction gets its own step size.",
      "Quick check: momentum of zero is which algorithm? Comment.")

topic("sigmoid", "ml basics", "fn_plot", ["The Sigmoid", "Vanishing Gradients"],
      ["squashing any number to 0…1", "flat ends, tiny slopes"],
      lambda r: ({"fn": "1/(1+exp(-x))", "x": [-6, 6], "y": [-.1, 1.15], "mode": "tangent", "at": [-5, -3, -1, 0, 1, 3, 5], "label": "σ(x) = 1 / (1 + e⁻ˣ)"}, {}),
      dict(q=["Why did early neural networks stop learning?", "What's wrong with the sigmoid function?"],
           wrong=["People think the sigmoid is perfect. Its flat ends kill learning.", "You'd think a smooth curve trains well. Check its slopes."],
           bet=["I bet the slope out here is almost zero.", "I bet the slope goes almost flat at both ends."],
           wow=["Why is the sigmoid steep in the middle, flat at the ends?", "Where does the S-curve's slope actually vanish?"]),
      [["The sigmoid squashes any number into the range zero to one.", "Big negative goes to zero, big positive goes to one."],
       ["In the middle, it's steep: the slope is one quarter.", "Near zero, the slope is at its biggest, one quarter."],
       ["Far out, it's flat: the slope is nearly zero.", "Out at the ends, the tangent lies flat."],
       ["Learning multiplies these slopes layer after layer, so the signal fades. That's the vanishing gradient.", "Multiply tiny slopes through many layers, and the gradient vanishes."]],
      [["That's why modern networks use ReLU: its slope is one for every positive input.", "Even at best, one quarter per layer: ten layers shrink the gradient a millionfold."]],
      ["So the next time someone says vanishing gradients, remember:", "That's why deep nets dropped the sigmoid:"],
      "Part two: ReLU, the fix.",
      "Quick check: what's the sigmoid of zero? Comment.")

topic("relu", "ml basics", "fn_plot", ["ReLU", "The Simplest Fix"],
      ["zero, or the input itself", "slope one, never vanishing"],
      lambda r: ({"fn": "max(0, x)", "x": [-3, 3], "y": [-1, 3.2], "mode": "tangent", "at": [-2.5, -1.5, -.5, .5, 1.5, 2.5], "label": "ReLU(x) = max(0, x)"}, {}),
      dict(q=["What's the simplest function that made deep learning work?", "Why does max of zero and x power modern AI?"],
           wrong=["You'd think neurons need fancy curves. A bent line works better.", "People expect something clever. It's just a kink."],
           bet=["I bet the slope here is always zero or one.", "Zero or one. Nothing in between."],
           wow=["Why does deep learning love this flat-then-ramp function?", "Its slope jumps from zero to one. Instantly."]),
      [["ReLU outputs zero for negative inputs, and the input itself for positive ones.", "Negative in, zero out. Positive in, same number out."],
       ["On the left the slope is zero; on the right it's exactly one.", "Slope zero on the left, slope one on the right."],
       ["A slope of one doesn't shrink as it passes through layers.", "Multiplying by one, layer after layer, keeps the signal alive."],
       ["That's why it fixed the vanishing gradient.", "So deep networks can finally learn."]],
      [["The catch: a neuron stuck on the left gets slope zero forever. That's a dead ReLU.", "Leaky ReLU gives the left side a tiny slope so neurons never die."]],
      ["So the next time you see max of zero and x, remember:", "That's the line behind deep learning:"],
      "Part two: dead neurons, and the leaky fix.",
      "Quick check: ReLU of minus 4? Comment.")

topic("loss_curve", "ml basics", "descent", ["Reading a Loss Curve", "Fast, Then Slow"],
      ["big drops early, tiny gains later", "what training curves tell you"],
      _d_desc(lambda r, b: round(r.uniform(.05, .07), 3), iters=16),
      dict(q=["Why does training loss drop fast and then crawl?", "What does the shape of a loss curve tell you?"],
           wrong=["People think loss falls at a steady rate. It never does.", "You'd expect each step to help equally. Early steps help most."],
           bet=["I bet most of the progress happens in the first few steps.", "I bet the loss curve bends, not falls straight."]
           , wow=["Big jumps first, then tiny shuffles.", "Why does training loss drop fast, then crawl?"]),
      [["Far from the bottom, the slope is steep, so each step drops the loss a lot.", "Early on, the slope is big and so is each improvement."],
       ["Closer in, the slope flattens, and the steps shrink.", "Near the bottom, the ground is flat. Steps get small."],
       ["The corner plot shows it: a steep drop, then a long tail.", "That's the classic shape: steep, then flat."],
       ["That long tail is why training takes so long to finish.", "Most of training time is spent in the tail."]],
      [["A curve that flattens early and high usually means the learning rate is too small or the model too simple.", "If the loss goes up again on new data, that's overfitting, not learning."]],
      ["So the next time you watch a loss curve, remember:", "That's why training slows down:"],
      "Part two: learning rate schedules that speed up the tail.",
      "Quick check: if loss is flat from step one, what's the first thing to check? Comment.")



# ----------------------------------------------------------------------------------------------- deep beats
# Substantive extra beats (why it works, cost, where it is used). The time budget decides how many a short gets;
# they are interleaved between the core beats so the animation keeps playing under them.
DEEP = {
    "binary_search": ["Each look removes half of what's left, so the work grows with the number of halvings, not the size of the list. That's log n.",
                      "Your phone does this every time it finds a contact, and databases do it on sorted indexes millions of times a second.",
                      "The only requirement is order. Without it, the middle tells you nothing about either half."],
    "binary_search_missing": ["Binary search keeps one promise the whole time: everything left of low is smaller, everything right of high is bigger.",
                              "When the window is empty, that promise still holds, so low marks the exact border between smaller and bigger.",
                              "Libraries call this lower bound, and it's how sorted containers decide where new items go."],
    "linear_search": ["Every check rules out one number and nothing else, so on average you read half the list.",
                      "Double the list and you double the work. That's what linear time means.",
                      "For tiny lists it's actually the fastest option: no sorting, no setup, just a loop."],
    "bubble_sort": ["After the first pass the largest value is in place. After the second, the second largest. So n minus one passes always suffice.",
                    "Each pass compares every neighbouring pair it touches, which adds up to about n squared over two comparisons.",
                    "It's stable: equal values never jump over each other, because we only swap when the left one is strictly bigger."],
    "selection_sort": ["Every round scans everything that's left, so the comparisons add up to n times n minus one, over two.",
                       "But it never makes more than n minus one swaps, which matters when writing to memory is expensive.",
                       "Heap sort keeps the same idea, pick the smallest, but stores the rest in a heap so each pick costs only log n."],
    "insertion_sort": ["Each new card moves left only past the cards bigger than it, so a nearly sorted hand takes almost no work.",
                       "Worst case, a reversed list, every card slides all the way: about n squared over two shifts.",
                       "Python's built-in sort and Java's both run insertion sort on small runs before merging them."],
    "two_pointer": ["Moving the left pointer is safe: with a sum too small, that left number can't pair with anything we haven't ruled out.",
                    "Each step moves one pointer inward, so the whole search takes at most n minus one steps.",
                    "Compare that with trying every pair: n squared over two. Sorting first and then squeezing is far cheaper."],
    "quick_partition": ["Partitioning touches each element once, so one pass costs linear time.",
                        "If the pivot lands near the middle every time, the list halves at each level: n log n overall.",
                        "Pick the worst pivot every time and each split removes only one element, which drags it back to n squared."],
    "kadane": ["The rule is simple: a running sum that has gone negative can only drag down whatever comes next.",
               "Each number is visited once, so it runs in linear time with two variables of memory.",
               "The same trick finds the best stretch of profits in a price history, or the strongest signal in noisy data."],
    "log_n": ["Logs undo exponents: two to the fourth is sixteen, so log base two of sixteen is four.",
              "That's why log n grows so slowly. A thousand items needs ten halvings, a million needs twenty.",
              "Anything that cuts the problem in half each step, searches, balanced trees, divide and conquer, costs log n steps deep."],
    "sieve": ["Every composite number has a prime factor no bigger than its square root, which is why we can stop early.",
              "We never divide anything. We only count forward in steps of p, which is why the sieve is so fast.",
              "Its running time is n times log log n, which is almost linear in practice."],
    "fizzbuzz": ["Interviewers use it because it checks one thing: can you order conditions so the most specific case comes first.",
                 "The whole pattern repeats every {both} numbers, so you could precompute one cycle and loop it.",
                 "With three rules the same idea works: test the combined cases before the single ones."],
    "square_gaps": ["Picture a k by k square of dots. To grow it to k plus one, you add a row, a column, and one corner dot.",
                    "That's k plus k plus one: always an odd number, and two more than the last gap.",
                    "So squares are sums of odd numbers: one, one plus three, one plus three plus five, and so on."],
    "pascal_sierpinski": ["Only whether a number is odd or even matters for the colouring, and odd plus even is odd, even plus even is even.",
                          "So the parity pattern follows its own tiny rule, the same as the rule that draws Sierpinski's triangle.",
                          "The number of odd entries in row n is two to the number of ones in n written in binary."],
    "dice_sums": ["Thirty six outcomes, all equally likely, as long as we tell the two dice apart.",
                  "Each total is a diagonal of the grid, and the middle diagonal is the longest one.",
                  "Add a third die and the counts start to look like a bell curve: that's the central limit theorem waking up."],
    "coin_flips": ["The fraction of heads wobbles by about one over the square root of the number of flips.",
                   "So a hundred flips usually lands within ten percent of a half, and ten thousand within one percent.",
                   "Polls, A B tests and casinos all rely on this: enough samples, and luck averages out."],
    "lcm_multiples": ["The least common multiple uses each prime factor as many times as the larger number needs it.",
                      "Their greatest common divisor is the shared part, so a times b over the gcd removes the double count.",
                      "Two gears with those tooth counts line up again after exactly the least common multiple of teeth."],
    "hash_table": ["The hash is computed in constant time, so finding the bucket doesn't depend on how many keys are stored.",
                   "As long as keys spread evenly, each bucket holds about keys divided by buckets, the load factor.",
                   "Python dictionaries, JavaScript objects and database indexes all work this way."],
    "hash_collisions": ["The pigeonhole principle: put more pigeons than holes, and some hole holds two.",
                        "Chaining keeps every key: the bucket becomes a small list, and a lookup walks it.",
                        "With a good hash the chains stay short on average, so lookups still take about constant time."],
    "hash_resize": ["The load factor is keys per bucket. Most tables resize when it passes about three quarters.",
                    "Doubling means every key needs a new bucket, because the bucket is the hash mod the table size.",
                    "Resizing costs n once, but it buys n more inserts, so each insert pays only a constant on average."],
    "hash_lookup": ["The same key always produces the same hash, so the lookup goes to exactly the bucket the insert used.",
                    "Only keys in that one chain get compared, never the rest of the table.",
                    "That's why keys must not change after insertion: a different hash means a different bucket."],
    "bfs": ["The queue is first in, first out, so nodes leave it in order of distance from the start.",
            "Every node and every edge is handled once, so the whole search is linear in the size of the graph.",
            "It finds the fewest hops, which is exactly right when every road counts the same."],
    "dfs": ["The stack, or the recursion, is the trail of breadcrumbs back to where you came from.",
            "Like breadth-first search, it touches every node and edge once: linear time.",
            "It's the tool for mazes, cycle detection, and figuring out which pieces of a graph are connected."],
    "dijkstra": ["The closest unsettled node is final, because any other route would pass through something farther away first.",
                 "That argument needs every road to have a non-negative length.",
                 "With a priority queue the whole thing runs in about edges times log of nodes."],
    "topo_sort": ["A node with zero arrows coming in has nothing left that must happen before it.",
                  "Removing it can only lower the counts of other nodes, so the process keeps finding new zeros until it's done.",
                  "Build tools, spreadsheets and course planners all order their work this way."],
    "bfs_friends": ["The first ring is your friends, the second their friends, and so on outward.",
                    "Because rings are finished in order, the first time someone is reached is by the shortest chain.",
                    "With a hundred friends each, two hops can reach ten thousand people, which is why networks feel so small."],
    "matrix_transform": ["Linear means two things: grid lines stay straight and parallel, and the origin stays put.",
                         "So knowing where i hat and j hat land pins down every other point in the plane.",
                         "Multiplying a matrix by a vector is just: x copies of the first column plus y copies of the second."],
    "shear": ["In a shear, one direction stays fixed, and every point slides parallel to it, farther the higher it is.",
              "The base of the square stays the same and so does its height, so the area cannot change.",
              "That's why its determinant is exactly one."],
    "rotation_matrix": ["Rotation keeps every length and every angle, so the square stays a square.",
                        "The new i hat is cos theta, sin theta: just the point at angle theta on the unit circle.",
                        "Rotating by one angle and then another is the same as multiplying their matrices."],
    "determinant": ["Every region scales by the same factor, because the grid squares all become identical parallelograms.",
                    "For a two by two matrix that factor is a times d minus b times c.",
                    "Apply two matrices in a row and the area factors multiply: the determinant of a product is the product of determinants."],
    "negative_det": ["Orientation is the order of the arrows: is j hat counterclockwise or clockwise from i hat.",
                     "A negative determinant means that order flipped, like looking in a mirror.",
                     "The size of the number is still the area factor; only the sign records the flip."],
    "singular_matrix": ["When both columns point along the same line, every combination of them stays on that line.",
                        "The plane gets crushed into one dimension, and the area of every shape becomes zero.",
                        "Different points land on the same spot, so no matrix can send them back: there's no inverse."],
    "eigenvectors": ["An eigenvector satisfies A v equals lambda v: the matrix only scales it.",
                     "To find them, ask when A minus lambda times the identity squashes something to zero: its determinant must be zero.",
                     "Google's original PageRank was an eigenvector of the web's link matrix."],
    "matrix_compose": ["The product's first column is where i hat ends up after both motions, and the same for j hat.",
                       "Matrix multiplication is defined exactly so that this works.",
                       "Rotating and then shearing is not shearing and then rotating, which is why A B usually isn't B A."],
    "derivative": ["The derivative at a point is the slope of the tangent line there: how fast the output changes per unit of input.",
                   "For x cubed minus three x it's three x squared minus three, which is zero at minus one and one, the hilltop and the valley.",
                   "Speed is the derivative of position, and acceleration is the derivative of speed."],
    "integral_area": ["Each rectangle is height times width, and the sum of them estimates the area.",
                      "Doubling the rectangles roughly halves the error for this kind of estimate.",
                      "The integral is the number those sums approach as the widths shrink to zero."],
    "limit_secant": ["For x squared, the secant slope between x and x plus h is exactly two x plus h.",
                     "As h shrinks, that plus h fades away, leaving two x.",
                     "That limiting slope is the derivative. It's defined by a limit precisely because h can't actually be zero."],
    "newton_method": ["Near the root, the curve looks almost like its tangent line, so following the tangent lands very close.",
                      "The error roughly squares every step, which is why the number of correct digits about doubles.",
                      "Calculators and computers use refinements of this to compute square roots and solve equations."],
    "exp_derivative": ["Any exponential has a slope proportional to its height. For e to the x, that constant is exactly one.",
                       "That's what makes e natural: it's the base where growth rate equals current size.",
                       "It's why populations, interest and radioactive decay are all written with e."],
    "sine_wave": ["Sine theta is the height of the point; cosine theta is its horizontal position.",
                  "One full lap is two pi radians, so the wave repeats every two pi.",
                  "Sound, light and alternating current are all built from these waves."],
    "radians": ["A full turn is two pi radians, because the circumference is two pi radii.",
                "Measuring angles by arc length is what makes the derivative of sine exactly cosine.",
                "For small angles, sine of x is almost x, but only when x is in radians."],
    "euler_identity": ["e to the i theta has length one for every theta, so it always sits on the unit circle.",
                       "Its real part is cosine theta and its imaginary part is sine theta.",
                       "Multiplying complex numbers adds their angles, which is why the exponential turns into rotation."],
    "birthday_paradox": ["Twenty three people make two hundred fifty three pairs, and every pair is a chance to match.",
                         "The chance that nobody matches shrinks with every extra pair, multiplying together fast.",
                         "Security engineers use this: a hash with n outputs starts colliding after about the square root of n tries."],
    "gradient_descent": ["The gradient is the direction of steepest increase, so its negative is the quickest way down, locally.",
                         "The learning rate sets the step size: too small is slow, too big overshoots.",
                         "Neural networks do exactly this, except the bowl has millions of dimensions instead of two."],
    "learning_rate": ["Along a steep direction, a step bigger than two divided by the curvature lands higher than where it started.",
                      "Then the next step is bigger still, and the loss grows instead of shrinking.",
                      "That's why practitioners start with a small rate and lower it further as training goes on."],
    "momentum": ["Momentum keeps a running velocity: most of the last step, plus the new gradient.",
                 "Across a narrow valley the pushes alternate sides and cancel; along it they all point the same way and add up.",
                 "Popular optimisers like Adam combine momentum with a separate step size for each direction."],
    "sigmoid": ["The steepest slope of the sigmoid is one quarter, at zero, and it falls toward zero at both ends.",
                "Backpropagation multiplies one such slope per layer, so ten layers can shrink the signal enormously.",
                "That's the vanishing gradient, and it's why deep networks were so hard to train before ReLU."],
    "relu": ["ReLU passes positive inputs straight through and blocks negative ones.",
             "Its slope is exactly one on the positive side, so gradients pass through many layers without shrinking.",
             "It's also cheap: one comparison instead of an exponential."],
    "loss_curve": ["Near the start, the gradient is large, so each step removes a big chunk of the loss.",
                   "Near the minimum, the bowl is flat, so the gradient and the steps shrink together.",
                   "That's why loss curves fall fast and then crawl, and why learning rate schedules exist."],
}

MORE = {  # further depth for the long (61 s+) cut
    "linear_search": ["If the item isn't there at all, you only find out after checking every single number.", "Searching a sorted list this way wastes the order you already paid for."],
    "selection_sort": ["It isn't stable: a long-distance swap can jump one equal value over another.", "Its running time doesn't care about the input: sorted, random or reversed, the comparisons are the same."],
    "insertion_sort": ["It sorts in place, using no extra memory beyond the one card in your hand.", "It's also online: it can sort numbers as they arrive, one at a time."],
    "two_pointer": ["The same squeeze finds the closest pair to a target, or the widest container between two walls.", "Hash sets solve unsorted pair sums in one pass too, by remembering what you've seen."],
    "quick_partition": ["Partitioning is also how you find the median without sorting: keep only the side that contains the middle.", "Real libraries pick the median of three samples as the pivot to dodge the worst case."],
    "kadane": ["It's a tiny example of dynamic programming: the best run ending here depends only on the best run ending one step earlier.", "To recover the run itself, remember where the current streak started whenever you reset."],
    "log_n": ["Logs turn multiplication into addition, which is why a million is only about twice as many halvings as a thousand.", "Base doesn't matter much: log base two and log base ten differ by a constant factor of about three point three."],
    "fizzbuzz": ["You can also write it with no modulo at all: keep two counters and reset each when it reaches its number.", "The interesting cases are exactly the common multiples, which is why the lcm controls the whole pattern."],
    "square_gaps": ["The sum of the first n odd numbers is n squared, a fact the ancient Greeks proved with dots in an L shape.", "The same picture works for cubes: each new layer of a cube adds three k squared plus three k plus one."],
    "pascal_sierpinski": ["Entry k of row n counts the ways to choose k items from n.", "Lucas's theorem explains the pattern: the entry is odd exactly when k's binary digits fit inside n's."],
    "dice_sums": ["Two and twelve each have exactly one way to happen, which is why they're the rarest rolls.", "Board games put the most valuable spaces about seven steps apart for exactly this reason."],
    "coin_flips": ["The count of heads minus tails can wander far from zero, even while the fraction settles at one half.", "Ten heads in a row is rare, but in a thousand flips a streak like that is quite likely somewhere."],
    "lcm_multiples": ["Euclid's algorithm finds the gcd fast: replace the bigger number with the remainder until it hits zero.", "For four and six the gcd is two, so the lcm is twenty four over two: twelve.", "Planets, traffic lights and repeating schedules all realign after a least common multiple."],
    "hash_table": ["Keys don't have to be words: anything you can turn into a number, like a tuple or a date, can be hashed.", "The table trades memory for speed: empty buckets are wasted space, kept on purpose to make lookups fast."],
    "hash_collisions": ["The alternative to chains is open addressing: if a bucket is taken, try the next one along.", "Attackers can craft keys that all collide, which is why many languages randomise their hash functions."],
    "hash_resize": ["Some systems grow gradually instead, moving a few keys per insert, so no single operation stalls.", "Shrinking works the same way in reverse when the table becomes mostly empty."],
    "hash_lookup": ["Average lookup cost is about one plus the load factor, no matter how many keys there are in total.", "That's why lookups barely slow down as the table grows, as long as it keeps resizing."],
    "dfs": ["Recursion uses the call stack as the stack, so a very deep graph can overflow it.", "The order nodes finish in gives a topological sort of a dependency graph."],
    "topo_sort": ["There can be many valid orders; ties are broken any way you like.", "Depth-first search gives another order: list each node after everything it points to is finished, then reverse."],
    "bfs_friends": ["Real social graphs have a few hugely connected people, which makes the hops even shorter.", "Recommendations like people you may know are often just your two-hop ring, ranked by mutual friends."],
    "shear": ["Shears keep one direction fixed: vectors along it are eigenvectors with eigenvalue one.", "Combine a horizontal and a vertical shear and you no longer have a shear: the area is still kept, but nothing stays fixed."],
    "rotation_matrix": ["Rotation matrices are orthogonal: the columns are perpendicular and each has length one.", "Their inverse is just their transpose, which is why undoing a rotation is so cheap."],
    "determinant": ["In three dimensions the determinant measures volume instead of area, for the same reason.", "If the determinant is zero, some direction is squashed flat, and the matrix can't be undone."],
    "negative_det": ["Every mirror has determinant minus one: area is kept, orientation is reversed.", "In three dimensions a negative determinant turns a right hand into a left hand."],
    "singular_matrix": ["The rank counts how many dimensions survive: here, one.", "The vectors that get sent to zero form a line too, called the null space."],
    "matrix_compose": ["Associativity holds: A times B, then C, equals A, then B times C, because it's the same chain of motions.", "Graphics engines combine dozens of transforms into one matrix per frame for exactly this reason."],
    "exp_derivative": ["Every other exponential is e to some multiple of x, which is why e is the natural base.", "Its Taylor series, one plus x plus x squared over two and so on, is built so each derivative gives the same series back."],
    "limit_secant": ["Newton and Leibniz built calculus on this idea, and limits made it rigorous two centuries later.", "Computers approximate derivatives exactly this way, with a small h instead of zero."],
    "sine_wave": ["Cosine is the same wave shifted by a quarter turn, because the horizontal shadow leads the vertical one.", "Speed up the walk around the circle and the wave gets a higher frequency: that's pitch in sound."],
    "radians": ["An arc of angle theta on a circle of radius r has length r times theta, with no conversion factor.", "That clean formula is the whole reason mathematicians prefer radians."],
    "momentum": ["With momentum beta, the effective step along a steady slope grows to about one over one minus beta times larger.", "So a beta of nine tenths makes consistent directions move about ten times faster."],
    "sigmoid": ["The sigmoid's slope is the output times one minus the output, so it's largest when the output is one half.", "It's still used at the very end of networks, to turn a score into a probability."],
    "relu": ["A network of ReLUs is made of flat pieces glued together, and enough pieces can approximate any curve.", "Because half the neurons output zero, the network is sparse, which also makes it faster."],
    "eigenvectors": ["A matrix with two independent eigenvectors becomes a simple stretch if you use those lines as your axes.", "That change of view is called diagonalising, and it makes repeated multiplication easy."],
}

# ----------------------------------------------------------------------------------------------- spec builder
def topics():
    return [{"id": t["id"], "area": t["area"], "type": t["type"], "title": t["titles"][0],
             "summary": t["subs"][0].split("{")[0].strip() or t["titles"][1]} for t in TOPICS.values()]


def _rng(topic_id, seed):
    return random.Random(zlib.crc32(f"{topic_id}:{seed}".encode()))


def _pick(r, x):
    return r.choice(x) if isinstance(x, (list, tuple)) else x


def _spans(words, head=0.08, tail=0.92):
    """Fractions of the step list per scene: hook [0, head], beats share [head, tail] by words, ending [tail, 1]."""
    n = len(words)
    out = [[0.0, head]]
    core = words[1:-1]
    tot = sum(core) or 1
    a = head
    for w in core:
        b = a + (tail - head) * w / tot
        out.append([round(a, 3), round(b, 3)])
        a = b
    out.append([round(a, 3), 1.0])
    return out[:n]


def _assemble(t, visual, facts, r, seconds, voice, hook_shape=None):
    seconds = max(20, min(180, float(seconds or 40)))
    shape = hook_shape or r.choice(["q", "wrong", "bet", "wow"])
    hook = _fmt(_pick(r, t["hooks"][shape]), facts)
    seq = [(_fmt(_pick(r, [x.lstrip("?") for x in b]), facts), str(b[0]).startswith("?")) for b in t["beats"]]
    core = [x for x, o in seq if not o]
    opt = [x for x, o in seq if o]
    extras = [_fmt(_pick(r, e), facts) for e in t["extra"]]
    deep = [_fmt(x, facts) for x in DEEP.get(t["id"], t.get("deep", [])) + MORE.get(t["id"], [])]
    r.shuffle(deep)
    # time budget: ~3.0 words/s at speed 1 (Kokoro, measured), ~0.35 s between scenes. Fill it with real beats in a seeded order.
    budget = seconds * 3.0 * 1.03
    used = lambda xs: sum(_words(x) for x in xs) + 0.35 * 3.0 * (len(xs) + 2) + _words(hook) + 14
    pool = (opt + extras[:1] + deep[:1] + extras[1:] + deep[1:]) if r.random() < .5 else (opt + deep[:1] + extras + deep[1:])
    must = []
    if seconds >= 61:  # the long version always carries a real extra beat (a mistake or worked example) and some depth
        must = (extras[:1] + deep[:1]) if extras else deep[:2]
        pool = [x for x in pool if x not in must]
    add = list(must)
    for x in pool:
        if used(core + add + [x]) <= budget and not any(_similar(x, y) for y in add):
            add.append(x)
    # optional beats keep their place in the explanation; extras/deep go between steps (never after the payoff),
    # so the visual keeps playing under them
    chosen = [x for x, o in seq if not o or x in add][:-1]
    ins = [x for x in add if x not in opt]
    slots = list(range(max(2, (len(chosen) + 1) // 2), len(chosen) + 1)) or [len(chosen)]  # after the idea is on screen
    r.shuffle(slots)
    for j, x in enumerate(ins):
        pos = sorted(slots[: len(ins)])[j % len(slots)] + j if len(ins) <= len(slots) else len(chosen) - 0
        chosen.insert(min(pos, len(chosen)), x)
    chosen.append(core[-1])
    ending = r.choice(["loop", "loop", "part2", "quiz"])
    if ending == "loop":
        last = _fmt(_pick(r, t["loop"]), facts) + " " + hook  # flows straight back into the opening line
        if not last.endswith((".", "?", "!")):
            last += "."
    elif ending == "part2":
        last = _fmt(t["next"], facts) + " " + r.choice(["Follow so you don't miss it.", "That's next.", "Coming up next."])
    else:
        last = _fmt(t["quiz"], facts)
    if seconds >= 61:  # recap beat before the payoff: the topic's own one-line summaries, in a seeded order
        subs = [_fmt(x, facts) for x in t["subs"] if _fmt(x, facts)]
        r.shuffle(subs)
        if len(subs) >= 2:
            rc = subs[0][0].upper() + subs[0][1:]
            chosen.insert(len(chosen) - 1, r.choice(["To recap. ", "So, in one line. ", "The whole idea. "]) + rc + ".")
    quiz_beat = None
    if seconds >= 61 and ending != "quiz":  # a think-about-it beat before the ending (answer lands in part 2 / comments)
        quiz_beat = _fmt(t["quiz"], facts).replace(" Comment your answer.", "").replace(" Comment it.", "").replace(" Comment.", "")
        quiz_beat = re.sub(r"^Quick check: ", r.choice(["Before you go: ", "Try this one: ", "Quick check: "]), quiz_beat) + " Think about it."
        chosen.append(quiz_beat)
    lines = [hook] + chosen + [last]
    # pace: fit the target length by speed (within a natural range), never by padding
    words = sum(_words(x) for x in lines)
    gap = round(r.uniform(.35, .7), 2) if seconds >= 61 else 0  # long versions breathe: the animation plays between lines
    est = lambda g, sp: (words / 3.0 + 0.35 * len(lines)) / sp + g * (len(lines) - 2) + (1.4 if quiz_beat else 0)
    speed = round(max(0.98, min(1.12, est(0, 1) / seconds * r.uniform(.98, 1.03))), 2)
    if seconds >= 61:  # must reach the 1-minute mark: first more room between lines (<= 1 s), then slower speech (>= 0.9)
        speed = round(r.uniform(.96, 1.02), 2)
        while est(gap, speed) < seconds + 1 and gap < 1.0:
            gap = round(gap + .05, 2)
        while est(gap, speed) < seconds + 1 and speed > 0.9:
            speed = round(speed - .01, 2)
    spans = _spans([_words(x) for x in lines], head=round(r.uniform(.06, .11), 3), tail=round(r.uniform(.88, .94), 3))
    title = _pick(r, t["titles"])
    sub = _fmt(_pick(r, t["subs"]), facts)
    layout, ts = r.choice(["a", "b", "c"]), r.choice(["classic", "kicker", "rule"])
    base = {"type": t["type"], **visual, "title": title, "subtitle": sub, "layout": layout, "titleStyle": ts}
    if ts == "kicker":
        base["kicker"] = t["kicker"]
    base = {k: v for k, v in base.items() if v is not None}
    scenes = []
    for i, (line, sp) in enumerate(zip(lines, spans)):
        v = dict(base, span=sp)
        # motion hints for the runtime's animation layer (47-motion.js): the payoff beat lands with Flash + FocusOn while
        # everything else recedes; asides (a mistake, a deeper point) circle what they talk about; the recap pulls back wide
        if line == core[-1]:
            v["motion"] = {"payoff": True, "emphasis": "flash"}
        elif line in ins:
            v["motion"] = {"emphasis": "circumscribe"}
        elif seconds >= 61 and i == len(lines) - 2 and line != quiz_beat:
            v["motion"] = {"camera": "wide"}
        elif i == len(lines) - 1:
            v["motion"] = {"emphasis": "none"}
        sc = {"say": line, "visual": v}
        if ending == "quiz" and i == len(lines) - 1:
            sc["pause"] = 1.6
        elif quiz_beat and line == quiz_beat:
            sc["pause"] = 1.4
        elif gap and 0 < i < len(lines) - 1:
            sc["pause"] = gap
        scenes.append(sc)
    vo = voice or r.choice(VOICES)
    mood = r.choice(MOODS)
    spec = {
        "title": title, "format": "vertical", "theme": "chalk", "fps": 30, "targetSeconds": round(seconds),
        "voice": {"voice": vo, "speed": speed},
        "music": {"mood": "none"} if mood == "none" else {"mood": mood, "volume": 0.07},
        "captionStyle": "pop", "captionWords": 4, "captionY": 0.7625,
        "transition": "cut", "end": "cut", "progress": False, "chrome": {"chapter": False, "term": False},
        "loop": ending == "loop",
        "mathshort": {"topic": t["id"], "hook": shape, "ending": ending, "layout": layout, "titleStyle": ts},
        "scenes": scenes,
    }
    return spec


def make_spec(topic_id, seed=1, seconds=40, voice=None):
    if topic_id not in TOPICS:
        raise KeyError(f"unknown topic {topic_id!r}; see topics()")
    t = TOPICS[topic_id]
    r = _rng(topic_id, seed)
    visual, facts = t["data"](r)
    spec = _assemble(t, visual, facts, r, seconds, voice)
    spec["mathshort"]["seed"] = seed
    return spec


# ----------------------------------------------------------------------------------------------- outline → spec (local LLM)
_FIELDS = {
    "algo_array": {"values", "algo", "target", "view"}, "num_grid": {"mode", "n", "cols", "start", "k", "rows", "target", "seed", "a", "b", "faces", "per"},
    "descent": {"a", "b", "rot", "lr", "momentum", "start", "iters", "range"}, "linmap": {"matrix", "matrices", "show", "vector", "range"},
    "circle_fn": {"angles", "wave", "formula", "labels"}, "buckets": {"keys", "m", "hash", "find", "resize"},
    "graph_walk": {"nodes", "edges", "algo", "start", "target", "directed", "weights"},
    "fn_plot": {"fn", "x", "y", "mode", "at", "from", "to", "ns", "x0", "hs", "iters", "label"},
}


def make_spec_from_outline(o):
    """o = {"type", "data": {...visual fields}, "title", "subtitle"?, "hook", "beats": [str…] (3–7), "ending"?: str,
    "voice"?, "seconds"?, "seed"?, "layout"?, "titleStyle"?, "kicker"?}. Only whitelisted data fields pass through."""
    typ = o.get("type")
    if typ not in TYPES:
        raise ValueError(f"type must be one of {TYPES}")
    data = {k: v for k, v in (o.get("data") or {}).items() if k in _FIELDS[typ]}
    clean = lambda s, n=40: re.sub(r"\s+", " ", str(s or "")).strip()[: n * 8]
    beats = [clean(b) for b in (o.get("beats") or []) if clean(b)][:7]
    if len(beats) < 3:
        raise ValueError("need at least 3 beats")
    seed = int(o.get("seed", 1))
    r = _rng("outline:" + clean(o.get("title")), seed)
    t = dict(id="custom", type=typ, titles=[clean(o.get("title"), 8) or "Untitled"], subs=[clean(o.get("subtitle"), 12)],
             hooks={"q": [clean(o.get("hook")) or beats[0]]}, beats=[[b] for b in beats[:-1]] + [[beats[-1]]], extra=[],
             loop=["So remember:"], next="Part two is next.", quiz=clean(o.get("ending")) or "What would you try next? Comment.",
             kicker=clean(o.get("kicker"), 4).upper() or "MATH")
    spec = _assemble(t, data, {}, r, o.get("seconds", 40), o.get("voice"), hook_shape="q")
    if o.get("ending"):  # the outline's own last line wins over the generated ending
        spec["scenes"][-1]["say"] = clean(o["ending"])
        spec["loop"] = False
        spec["mathshort"]["ending"] = "outline"
    for sc in spec["scenes"]:
        if o.get("layout") in ("a", "b", "c"):
            sc["visual"]["layout"] = o["layout"]
        if o.get("titleStyle") in ("classic", "kicker", "rule"):
            sc["visual"]["titleStyle"] = o["titleStyle"]
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import validate  # director/validate.py: strips anything a generated spec may never carry
        spec = validate.secure_spec(spec)
    except Exception:
        spec.pop("allowScripts", None)
    spec["mathshort"]["topic"] = "custom"
    return spec


# ---- math3d hook (M-3D): 3D topics (surface3d, vectors3d, neural_net3d, points3d) live in director/math3d.py ----
try:
    try:
        from . import math3d as _m3d
    except ImportError:
        import math3d as _m3d
    _m3d.register(sys.modules[__name__])
except Exception as _e:  # the 2D catalogue must keep working without it
    print(f"[mathshort] 3D topics unavailable: {_e}", file=sys.stderr)
# ---- end math3d hook ----


# ----------------------------------------------------------------------------------------------- CLI
def _write(spec, d):
    d = Path(d).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    (d / "video.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
    return d / "video.json"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--topic")
    ap.add_argument("--out")
    ap.add_argument("--batch", type=int)
    ap.add_argument("--outdir")
    ap.add_argument("--area")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--seconds", type=float, default=40)
    ap.add_argument("--voice")
    a = ap.parse_args(argv)
    if a.list:
        for t in topics():
            print(f"{t['id']:22} {t['area']:16} {t['type']:11} {t['title']}")
        return 0
    if a.topic:
        if not a.out:
            print(json.dumps(make_spec(a.topic, a.seed, a.seconds, a.voice), indent=1, ensure_ascii=False))
            return 0
        print(_write(make_spec(a.topic, a.seed, a.seconds, a.voice), a.out))
        return 0
    if a.batch:
        if not a.outdir:
            ap.error("--batch needs --outdir")
        ids = [t["id"] for t in topics() if not a.area or t["area"] == a.area]
        r = random.Random(a.seed)
        r.shuffle(ids)
        for i in range(a.batch):
            tid = ids[i % len(ids)]
            seed = a.seed + i // len(ids)
            print(_write(make_spec(tid, seed, a.seconds, a.voice), Path(a.outdir) / f"math-{tid.replace('_', '-')}-{seed}"))
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
