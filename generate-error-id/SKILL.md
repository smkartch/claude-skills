---
name: generate-error-id
description: Generate an error ID from the current Unix time for a new user-facing error message. Use whenever you add or split an error that returns an ID to the end user, and when the user asks for an error ID to paste in by hand.
---

The user identifies every user-facing error with a numeric ID taken from the Unix
time in seconds. The ID has no meaning. It only has to be unique and stable.

Unix time gives three properties the team wants:

- The IDs look arbitrary, so nobody reads a sequence or a category into them.
- The IDs increase, so a newer error carries a larger ID.
- The IDs do not run 1, 2, 3, so nobody guesses the next one or assumes a range.

## Generate the ID

Run the script. It prints one ID:

```bash
~/.claude/skills/generate-error-id/scripts/error-id.sh
```

For several errors in one pass, pass a count from 1 to 5:

```bash
~/.claude/skills/generate-error-id/scripts/error-id.sh 4
```

**Never write an ID from memory, and never edit a digit by hand.** An ID you
invent can collide with a real one. Always take the value the script prints.

## The script waits, and that is correct

One ID takes about a second. A batch takes about 11 seconds.

Do not treat this as a fault, and do not work around it. The wait is what makes
the IDs safe. Each ID is a second the script really watched pass, and the script
holds until the clock leaves its last ID behind. So a later run can only read
later seconds, and two runs can never pick the same ID. No shared file and no
central counter is needed.

Rules that follow from this:

- **Ask for every ID you need in one call.** One call for four IDs costs about
  11 seconds. Four separate calls cost about four times as much, and they land
  on consecutive seconds, which is the pattern the spacing exists to avoid. A
  batch spreads its IDs; repeated single calls do not.
- **Never end a run early.** No `timeout`, no `kill`, no Ctrl-C. The hold at
  the end is what keeps the last ID safe. A run that dies inside the second it
  just printed hands that same ID to the next run. This is tested and it
  collides every time.
- **Do not reimplement it.** `date +%s` on its own drops the spacing and the
  hold, which are the whole guarantee.

Backgrounding the script is fine. A background run still finishes, and the hold
still happens, so the IDs stay safe. Start it, do other work, and collect the
IDs when it exits. Two rules go with that:

- **Read the output only after the run exits.** A run in flight has printed
  part of its list. Those IDs are real, but you do not yet have them all.
- **Never start a second run while one is in flight.** Two runs at the same
  moment can read the same second. This is the one case the script cannot rule
  out, and backgrounding makes it easy to cause by accident.

If you background the script while writing code, do not put a placeholder in
the source and plan to fill it in. Write the error once you hold the real ID.

For more than five errors, call the script again once the first call returns.
Sequential calls stay safe.

## Use the ID

Put the ID in the ID field. Nothing else is required.

```go
errPathMissingAccountID = scuter.Error{
	ID:      1735589919,
	Fields:  []string{"path:account-id"},
	Name:    "subscription-context:path-missing-account-id",
	Message: "The account ID is missing and must be provided.",
}
```

**Read a nearby error in the same file and copy its shape.** The error type, the
fields it carries, and the wording of the message all vary by repo. The ID is a
bare numeric literal in Go code, so do not quote it.

Most tests compare the whole error value, so the ID travels inside the expected
literal and needs no assertion of its own.

### Repeating the ID in the message text

Some repos end the message with the ID in parentheses, so a user can quote it
from a screen without an API response:

```go
Message: "No resource could be found using the URL provided (1632457070).",
```

**Do this only when the file already does it.** It is the rule in
`gateway-context`, where every error follows it. Most other systems do not, and
their messages stay clean. Check the errors next to yours and match them. Never
add the parentheses to a repo that does not use them, and never strip them from
a repo that does.

## When to generate a new ID

Generate a new ID when you add an error, or when you split one error into two
distinct errors.

**Keep the existing ID** when you only reword a message, move the error to
another file, or rename the surrounding type. The ID belongs to the error, not
to the text. Users and support staff quote these IDs, and logs hold them, so a
changed ID breaks a real trail.

Delete the ID with the error. Never hand an old ID to a new error.

## Report what you generated

List each new ID and the error it names. The user needs this to search the code
and the logs later.

```
1735589919  subscription-context:path-missing-account-id
1735584727  subscription-context:path-missing-license-id
```
