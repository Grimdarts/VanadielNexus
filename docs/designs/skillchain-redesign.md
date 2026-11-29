# LC-33 Skillchain Calculator redesign

Use a scrollable list with a heading per final outcome and one card per route. Read the action sequence left to right. Put each player's name with their action, the final result after the double arrow, and the final burst elements on a separate muted line. For longer routes, list intermediate results and their burst elements below. Let text wrap with the content width and inherit the app text scale.

```text
Light · Lv. 3 · 2 routes
  Last Stand (COR player) → Savage Blade (RDM player) ⇒ Light
  Magic burst: Fire, Wind, Lightning, Light
```

Place the party title and member count above the list, with member actions and Sortie in their own toolbar. Keep Target, Maximum actions and Find routes in a compact two-row form. The calculator stays ready to use with manually entered parties.

```text
Party · 2 / 6
[Add member] [Edit] [Remove]  [ ] Plan for Sortie
  COR player · COR · Fomalhaut · 1 action

Target            [Light           ▼]  [Find routes]
Maximum actions   [3                ]
```
