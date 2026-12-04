# V2 business rules

- Only Teacher and Student. Owners/managers are permissions, not roles.
- Shared class identity is normalized name plus academic-year ID. Subject and year catalogues are shared.
- Classroom owner alone approves membership, incoming transfers and teaching requests. A subject assignment does not grant access to another teacher's gradebook.
- A pending transfer retains the prior approved class until destination-owner approval transactionally closes it.
- Publication targets every approved eligible classroom member; never a manually selected student list. Late approval receives only the common remaining time.
- Each publication/retake is an independent session. Default retake inclusion is practice/no academic credit. Practice assessment types never affect course totals.
- Submission is irreversible, idempotent and immediately graded. Never wait for class closure to release an individual result.
- Never-started participants are missing, not automatically graded zero. Corrections/excusals require authorized actor/reason and preserve original data.
- Course performance is included earned/possible points; GPA averages current subject grade-point mappings, not individual quiz mappings. GPA is provisional.
- Letter classification uses exact ratios against frozen thresholds; earned points round once using Decimal ROUND_HALF_UP. No AI grading or official transcript claims.
- AI output is untrusted, validated and teacher-approved before publication. No student PII is included in prompts.
