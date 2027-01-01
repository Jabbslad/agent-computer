PREFIX ?= /usr/local
BLOOD ?= blood

.PHONY: all install
all: agent-computer

agent-computer: package.blood $(wildcard src/*.blood)
	$(BLOOD) build --offline -o $@

install: agent-computer
	install -Dm755 agent-computer $(DESTDIR)$(PREFIX)/bin/agent-computer
	install -Dm644 -t $(DESTDIR)$(PREFIX)/share/agent-computer config/*.lua config/browser.conf
	install -Dm644 skills/agent-computer/SKILL.md $(DESTDIR)$(PREFIX)/share/agent-computer/SKILL.md
	install -Dm644 -t $(DESTDIR)$(PREFIX)/share/licenses/agent-computer LICENSE THIRD-PARTY-NOTICES
	install -Dm644 config/agent-computer.service $(DESTDIR)$(PREFIX)/share/systemd/user/agent-computer.service
	sed -i 's|/usr/local/bin/|$(PREFIX)/bin/|g' $(DESTDIR)$(PREFIX)/share/systemd/user/agent-computer.service
