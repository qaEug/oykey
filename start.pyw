"""Запуск подвійним клацанням, без вікна консолі. Вихід: значок біля годинника, «Вийти»."""
from oykey.__main__ import main

raise SystemExit(main([]))
