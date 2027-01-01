PREFIX ?= /usr/local
BLOOD ?= blood
SPI_DATA ?= /usr/share

ARCH := $(shell uname -m)
DIST := agent-computer-linux-$(ARCH)
SOURCE_DATE_EPOCH ?= 0

.PHONY: all install install-prebuilt archive
all: agent-computer

agent-computer: package.blood $(wildcard src/*.blood)
	$(BLOOD) build --offline --opt z --lto thin -o $@

agent-computer-tests: $(wildcard tests/*.blood)
	cd tests && $(BLOOD) build --offline -o ../$@

archive: agent-computer
	tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@$(SOURCE_DATE_EPOCH) \
		--transform='s|^|$(DIST)/|' -czf $(DIST).tar.gz \
		agent-computer Makefile config skills LICENSE THIRD-PARTY-NOTICES README.md GUIDE.md docs/agent-computer.svg docs/forbidden-button.png
	sha256sum $(DIST).tar.gz > $(DIST).tar.gz.sha256

install: agent-computer
install install-prebuilt:
	install -Dm755 agent-computer $(DESTDIR)$(PREFIX)/bin/agent-computer
	install -Dm644 -t $(DESTDIR)$(PREFIX)/share/agent-computer config/*.lua config/browser.conf config/desktop.conf
	sed -i 's|/usr/local/share/|$(PREFIX)/share/|g' $(DESTDIR)$(PREFIX)/share/agent-computer/desktop.conf
	install -Dm644 $(SPI_DATA)/dbus-1/services/org.a11y.Bus.service $(DESTDIR)$(PREFIX)/share/agent-computer/services/org.a11y.Bus.service
	install -Dm644 skills/agent-computer/SKILL.md $(DESTDIR)$(PREFIX)/share/agent-computer/SKILL.md
	install -Dm644 -t $(DESTDIR)$(PREFIX)/share/licenses/agent-computer LICENSE THIRD-PARTY-NOTICES
	install -Dm644 config/agent-computer.service $(DESTDIR)$(PREFIX)/share/systemd/user/agent-computer.service
	sed -i 's|/usr/local/bin/|$(PREFIX)/bin/|g' $(DESTDIR)$(PREFIX)/share/systemd/user/agent-computer.service
