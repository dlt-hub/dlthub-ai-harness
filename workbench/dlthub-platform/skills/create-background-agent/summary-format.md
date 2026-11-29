# The shape of `summary`

This file owns how every background agent writes its `summary`, the default section sets, and how
the ids in it become links. The field itself is in the dlt docs:
`https://dlthub.com/docs/hub/agents/agent-definitions.md#summary-structure`.

The platform renders `summary` as markdown on the run page, and it is the only field a reader sees
without opening the result. Every agent writes it the same way. Each agent's body states these
rules again under "Summary format", since the model reads the body and never this file, so a
change here is a change in every body that states them.

- **Markdown headings, each followed by short bullets.** Put no text before the first heading, no
  text outside a bullet, and no question or bracketed note next to a heading.
- **The same headings on every run of one agent**, in the same order, named for what that agent
  reports. Take the default for the kind of agent below and change it where the agent reports
  something else. Declare the set in the body and hold to it.
- **The finding comes first and the scope last.** The first section says what the run found; what
  it covered goes at the bottom, next to the detail a reader opens from there.
- **One or two plain sentences per bullet, one fact each.** Two verbs joined by `and` or `then`
  are two bullets.
- **A part of a finding is a bullet under it, nested one level.** A grade's categories and a
  check's broken instructions sit inside the finding they belong to. Only `##` headings, so every
  heading is a section a reader can scan for.
- **What the run could not cover goes in `Scope`.** Checks that did not apply, inputs that could
  not be read, a window that was cut short. An agent with no `Scope` section puts them in its last
  section, which is what `job-inspector` does with `Confidence`.
- **A markdown table only as the last thing in the last section**, when the agent reports rows.
  Its headers are lowercase and name the field in the row. A row that measured nothing stays out;
  how many there were belongs in `Scope` or in the tally above the table. **No rows means no
  table**, and a sentence in its place saying what was not measured. A placeholder row, with
  `none` in the first cell and the rest empty, reads as a broken report.
- **Every run id and job ref is a link**, wherever it falls, in a summary the deployment
  linkifies. The text is the id in a code span. The target is
  `<web ui base>/w/<workspace id>/runs/<id>` for a plain job run,
  `/w/<workspace id>/agents/<job ref>/runs/<id>` for a run of an agent job, and `/jobs/<job ref>`
  for a job. `dlt_runtime.urls` builds the base from the API base url and its `job_run_url`
  writes the plain run route for every run alike, so an agent run is moved onto the agent route
  by the caller, the only side that knows which job a run id belongs to.
- **Markdown only, no raw HTML.** The summary renderer in the web UI strips tags, so a `<details>`
  element folding a long list arrives as an empty section. A long list goes in as plain bullets.
- **Close every code span, and never escape a backtick with a backslash.** An unbalanced span
  swallows the rest of the line in the UI, and a backslash in front of a backtick renders as
  itself.
- **Plain language, none of the register a model falls into.** A summary is read by an engineer
  deciding what to do, so it states facts in the words the workspace uses. These shapes stay
  out, and the body of every agent names them:

  | out | in |
  |---|---|
  | `Nothing is owed`, `No action is required` | the sentence that says why: `The load added no column a transformation reads` |
  | `It is worth noting`, `Importantly`, `Notably`, `Overall`, `In summary` | the fact, with no opener in front of it |
  | `successfully`, `seamlessly`, `robust`, `comprehensive`, `leverage`, `delve` | the verb that happened: `loaded`, `read`, `found` |
  | `I found`, `my analysis`, `as an AI` | the finding, with no narrator |
  | `appears to`, `seems to` where the evidence settles it | the claim, with the confidence field carrying the doubt |
  | `not X but Y`, `X, not Y` | what is the case, stated once |

- **Every claim cites the artifact behind it, in the bullet that makes the claim.** The artifact
  goes in parentheses at the end, written as the entity or path the reader opens: for example
  (`job-runs/<run id>` line 52), or a workspace file such as (`pipelines/github.py` line 16).
  Quote the words that
  settle the point rather than paraphrasing them, so the reader validates the finding from the
  summary alone. A claim resting on nothing the reader can open says so, in the section that
  carries the doubt: `Confidence` for `job-inspector`.
- **No verdict label at the top.** State what was found; `passed` and the other output fields
  carry the verdict.

State the shape in the body and check it. `job-inspector` has the rules under "Summary format".
A heading, a bullet and a code span are what data settles, so anything reading the summary
afterwards checks them without a model. An agent that assembles its summary in Python around the
loop splits what the model wrote into bullets itself.

## Default sections

An agent that investigates, inspects or analyses an entity in the workspace takes the sections
`job-inspector` writes:

| heading | the bullets answer |
|---|---|
| `## Diagnosis` | What happened, where, and why; the bullet that carries the cause quotes its evidence with the source and the line |
| `## Recommendation` | What the reader does next: the target and the change, written as the instruction itself |
| `## Confidence` | What this rests on and what it leaves open; when nothing was left open, one bullet says so |

## Put the skeleton in the body

Prose rules about the shape are not enough. An agent given the full rule set in its body returned
one paragraph that closed with "Full detail in the Gaps/Recommendation/Scope sections" and carried
no sections at all. It held only once the body contained the literal block below and the body's
definition of `succeeded` required it.

The reason is in the schema. dltHub overwrites whatever a definition says about `summary` with its
own description, `Markdown. What you accomplished`, and the model reads that on every run. A
sentence asking for paragraphs sits next to your rules and wins ties. So show the shape rather
than describing it, and make writing it part of what `succeeded` means for this agent.

````markdown
Your `summary` is exactly this shape, with your own headings:

```
## Diagnosis
- <one fact, with its artifact in parentheses>
- <one fact>

## Recommendation
- <the target and the change, as the instruction itself>

## Confidence
- <what this rests on>
- <what it leaves open, or that nothing was left open>
```

Nothing before the first heading. Nothing outside a bullet. The same three headings on every run.
A summary that is one paragraph is a failed run however good its findings are.
````

Change the headings to the ones this agent reports, and keep the last two lines: they are what the
model weighs against dltHub's own description of the field.

## Linking the entities a summary names

An agent cannot write a link: its `run_context` carries no workspace id and no web UI base. It
marks each workspace entity it names as a code span holding dlt's entity shorthand,
`{type}/{unique id}`, the `id` of an `object` entry in a job result. The marks become links after
the loop:

| span | page | checked on the platform |
|---|---|---|
| `job-runs/<run id>` | the job run and its log, an agent job's run included | yes; the link reads `` `<job>` run #<number> `` |
| `job/<job ref>` | the job | yes |
| `pipeline/<pipeline name>` | the pipeline | yes |
| `pipeline-runs/<pipeline run id>` | the pipeline run and its trace | yes; the link reads `` `<pipeline>` pipeline run `` |
| `dataset/<dataset name>` | the dataset | no |
| `workspace/<workspace id>` | the workspace | only the agent's own is linked |

- **Only a typed span becomes a link.** A bare uuid, an untyped `` `jobs.ingest.load` `` or a CLI
  command stays text, so no id is linked as the wrong kind of entity.
- **An entity the platform does not know stays as written.** A pipeline run id typed as a job
  run, or an id the model made up, never becomes a dead link. An entity that cannot be checked
  (no SDK, no token, a network failure) is linked unchecked.
- **A log line is the run and the number of the line**: (`job-runs/<run id>` line 52). The run
  page shows the log, and the web UI has no link to a single line.
- `pipeline-runs` is not a dlt entity type: never use it as the `entity_type` of an input or an
  output.
- The body teaches the marks: "Name workspace entities" in the inspector's `AGENT.md` has the
  table the model reads, with the field each id comes from.

dltHub imports the agent folder's `agent.py` on a declared `run.agent("<ref>", ...)`, and calls
`validate_input(inputs)` before the loop and `validate_output(output)` after it. A decorated
function owns its own run and the module never reaches it, so it calls `link_summary` itself before
returning.

```python
from .links import link_summary


def validate_output(output: Dict[str, Any]) -> Dict[str, Any]:
    return link_summary(output)
```

`links.py` beside it does the work: `find_entities` reads the marks, `labels_from_platform`
checks them, and `linkify` writes the links. The inspector's folder holds both files. An agent
folder imports
only its own files, so an agent elsewhere copies `links.py` beside its own definition and calls it
from its own `agent.py`.
