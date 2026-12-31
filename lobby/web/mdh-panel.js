// Antigravity · Gemini / MDH panel
(function (global) {
  "use strict";

  var SPRITES = {
    politician: "/mdh/politician.svg",
    programmer: "/mdh/programmer.svg",
    wanderer: "/mdh/wanderer.svg",
    courier: "/mdh/courier.svg"
  };

  var PHASE_META = {
    human_preview: { label: "人类公示", shout: false, shoutText: "公示阶段：禁止喊话出价" },
    item_preview: { label: "道具公示", shout: false, shoutText: "公示阶段：禁止喊话出价" },
    auction: { label: "逐人拍卖", shout: true, shoutText: "拍卖阶段：允许喊话出价" },
    finished: { label: "成交结算", shout: false, shoutText: "本轮拍卖已结束" },
    battle: { label: "战斗轮", shout: false, shoutText: "决战阶段：禁止喊话" }
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function resolveSprite(raw) {
    if (typeof raw !== "string") return "";
    var key = raw.trim();
    if (key.indexOf("/mdh/") === 0) key = key.slice(5);
    if (key.slice(-4) === ".svg") key = key.slice(0, -4);
    return Object.prototype.hasOwnProperty.call(SPRITES, key) ? SPRITES[key] : "";
  }

  function formatCountdown(ms) {
    var n = Number(ms);
    if (!Number.isFinite(n) || n < 0) n = 0;
    var totalSec = Math.ceil(n / 1000);
    var mins = Math.floor(totalSec / 60);
    var secs = totalSec % 60;
    var mm = mins < 10 ? "0" + mins : String(mins);
    var ss = secs < 10 ? "0" + secs : String(secs);
    return mm + ":" + ss + "（" + (n / 1000).toFixed(1) + "秒）";
  }

  function renderHumanCard(human, index, isCurrent) {
    var h = human && typeof human === "object" ? human : {};
    var name = h.name != null && h.name !== "" ? String(h.name) : "未命名人类";
    var card = el("div", isCurrent ? "mdh-human-card mdh-human-current" : "mdh-human-card mdh-human-queued");

    var spriteSrc = resolveSprite(h.sprite);
    var avatarBox = el("div", "mdh-avatar-box");
    if (spriteSrc) {
      var img = document.createElement("img");
      img.className = "mdh-sprite";
      img.src = spriteSrc;
      img.alt = name;
      avatarBox.appendChild(img);
    } else {
      avatarBox.appendChild(el("div", "mdh-sprite-fallback", name.slice(0, 1)));
    }

    var info = el("div", "mdh-human-info");
    info.appendChild(el("div", "mdh-human-index", "第 " + (index + 1) + " 号"));
    info.appendChild(el("div", "mdh-human-name", name));
    info.appendChild(el("div", "mdh-human-identity", h.bio || ""));
    if (h.price != null) {
      info.appendChild(el("div", "mdh-human-price", "身价：" + String(h.price) + " M$"));
    }

    var values = Array.isArray(h.stats) ? h.stats : h.base;
    if (Array.isArray(values)) {
      var group = el('div', 'mdh-attributes');
      ['反应','力量','体力','速度'].forEach(function(label, i) {
        var value = values[i];
        if (!Number.isFinite(value)) return;
        var base = Array.isArray(h.base) && Number.isFinite(h.base[i]) ? h.base[i] : value;
        var delta = value - base;
        var row = el('div', 'mdh-attribute');
        var bar = el('meter', 'mdh-meter');
        bar.min = 0;
        // Base cap 8 plus the two stackable strength bonuses (+2 and +3).
        bar.max = Math.max(13, value);
        bar.value = value;
        bar.ariaLabel = label;
        row.title = label + '　基础 ' + base + '　当前 ' + value;
        row.appendChild(el('span', 'mdh-label', label));
        row.appendChild(bar);
        row.appendChild(el('b', 'mdh-value', value));
        row.appendChild(el('span', delta < 0 ? 'mdh-loss' : 'mdh-gain',
          delta ? (delta > 0 ? '+' : '') + delta : ''));
        group.appendChild(row);
      });
      info.appendChild(group);
    }
    if(Array.isArray(h.tags)) info.appendChild(el('div','mdh-tags',h.tags.join(' · ')||'无标签'));
    card.appendChild(avatarBox);
    card.appendChild(info);
    return card;
  }

  function renderShop(items, phase, onItem) {
    var section = el("section", "mdh-panel mdh-shop");
    var isAuction = phase === "auction";
    section.appendChild(
      el("h2", "mdh-panel-title", isAuction ? "道具商店（拍卖期间持续开放）" : "道具商店（道具公示中）")
    );
    section.appendChild(
      el(
        "div",
        isAuction ? "mdh-shop-state mdh-shop-open" : "mdh-shop-state mdh-shop-preview",
        isAuction ? "商店状态：开放中" : "商店状态：公示预览"
      )
    );

    if (!items.length) {
      section.appendChild(el("div", "mdh-empty", "当前暂无在售道具"));
      return section;
    }

    var list = el("ul", "mdh-item-list");
    for (var i = 0; i < items.length; i++) {
      var raw = items[i];
      var isObj = raw && typeof raw === "object";
      var itemName = isObj ? (raw.name != null && raw.name !== "" ? String(raw.name) : "未知道具") : String(raw);
      var li = el("li", "mdh-item-row");
      li.appendChild(el("span", "mdh-item-name", itemName));
      if (isObj && raw.price != null) li.appendChild(el("span", "mdh-item-price", String(raw.price) + " M$"));
      if (isObj && raw.stock != null) li.appendChild(el("span", "mdh-item-stock", "余" + String(raw.stock)));
      if (isObj && raw.desc != null && raw.desc !== "") li.appendChild(el("div", "mdh-item-desc", String(raw.desc)));
      if (!onItem && isObj && itemSource(raw.code)) li.appendChild(itemIcon(raw));
      if (onItem) {
        var tile = el("button", "supply");
        tile.type = "button";
        if (raw.rarity) tile.setAttribute("data-rarity", raw.rarity);
        tile.onclick = onItem.bind(null, raw, i);
        tile.appendChild(itemIcon(raw));
        tile.appendChild(el("b", "", itemName));
        if(raw.job){
          tile.appendChild(el("span","cardMeta",raw.job+" · "+raw.rarity));
          tile.appendChild(el("span",raw.reason?"unavailable":"usable",raw.reason||"可装备"));
        }
        tile.appendChild(el("small", "", raw.stock ? raw.price+" M$" : "售罄"));
        tile.disabled = !raw.stock;
        tile.title = "#"+(i+1)+" "+itemName+" "+(raw.desc||"");
        li.replaceChildren(tile);
      }
      list.appendChild(li);
    }
    section.appendChild(list);
    return section;
  }

  function renderMDH(root, state) {
    if (!root || typeof root.replaceChildren !== "function") return;
    var s = state && typeof state === "object" ? state : {};
    var phase = typeof s.phase === "string" ? s.phase : "human_preview";
    PHASE_META.finished={label:"本轮成交结算",shout:false,shoutText:"交易已结束"};
    var meta = Object.prototype.hasOwnProperty.call(PHASE_META, phase)
      ? PHASE_META[phase]
      : { label: "未知阶段", shout: false, shoutText: "当前禁止喊话" };

    var humans = Array.isArray(s.humans) ? s.humans : [];
    var items = Array.isArray(s.items) ? s.items : [];
    var rawLot = s.lot_index;
    var lotIndex = Number.isInteger(rawLot) && rawLot >= 0 ? rawLot : humans.length;

    var app = el("div", "mdh-app mdh-phase-" + phase.replace(/[^a-z0-9_-]/gi, ""));

    var header = el("header", "mdh-header");
    header.appendChild(el("h1", "mdh-title", "百万$人类"));
    var statusRow = el("div", "mdh-status-bar");
    statusRow.appendChild(el("span", "mdh-phase-badge", "当前阶段：" + meta.label));
    statusRow.appendChild(el("span", "mdh-countdown", "倒计时：" + formatCountdown(s.remaining_ms)));
    statusRow.appendChild(
      el("span", meta.shout ? "mdh-shout-badge mdh-shout-on" : "mdh-shout-badge mdh-shout-off", meta.shoutText)
    );
    header.appendChild(statusRow);
    app.appendChild(header);

    var main = el("main", "mdh-main");

    var currentPanel = el("section", "mdh-panel mdh-current-panel");
    currentPanel.appendChild(el("h2", "mdh-panel-title", "当前拍品 · 第 " + (lotIndex+1) + " 位"));
    if (lotIndex < humans.length) {
      currentPanel.appendChild(renderHumanCard(humans[lotIndex], lotIndex, true));
      if (s.highest_bid != null || s.current_bid != null) {
        var bidVal = s.highest_bid != null ? s.highest_bid : s.current_bid;
        var bidText = "当前最高出价：" + String(bidVal) + " M$";
        if (s.highest_bidder != null && s.highest_bidder !== "") {
          bidText += "（" + String(s.highest_bidder) + "）";
        }
        currentPanel.appendChild(el("div", "mdh-bid-info", bidText));
      }
    } else {
      currentPanel.appendChild(el("div", "mdh-empty", humans.length ? "全部人类拍品已展示完毕" : "暂无人类拍品"));
    }
    if (phase === "auction") main.appendChild(currentPanel);

    var queuePanel = el("section", "mdh-panel mdh-queue-panel");
    if (phase !== "auction") lotIndex = -1;
    var upcomingCount = lotIndex + 1 < humans.length ? humans.length - (lotIndex + 1) : 0;
    queuePanel.appendChild(el("h2", "mdh-panel-title", "待拍队列（" + upcomingCount + "）"));
    if (upcomingCount > 0) {
      var queueList = el("div", "mdh-queue-list");
      for (var q = lotIndex + 1; q < humans.length; q++) {
        queueList.appendChild(renderHumanCard(humans[q], q, false));
      }
      queuePanel.appendChild(queueList);
    } else {
      queuePanel.appendChild(el("div", "mdh-empty", "待拍队列为空"));
    }
    if (phase !== "battle" && phase !== "finished") main.appendChild(queuePanel);

    if (phase === "item_preview" || phase === "auction") {
      main.appendChild(renderShop(items, phase, s.onItem));
    }

    if (phase === "battle") {
      var battlePanel = el("section", "mdh-panel mdh-battle-panel");
      battlePanel.appendChild(el("h2", "mdh-panel-title", "决战舞台"));
      battlePanel.appendChild(el("div", "mdh-battle-status", "本场装备已生效 · 未决出冠军时，战斗结束 3 秒后自动进入下一轮公示"));
      main.appendChild(battlePanel);
    }

    app.appendChild(main);
    root.replaceChildren(app);
  }

  // The offline preview embeds the same whitelist without fetching local files.
  const embeddedItems = {};
  function itemSource(code) {
    if (typeof code !== "string" || !/^(?:[DPGU](?:0[1-9]|10)|E0[1-8])$/.test(code)) return "";
    return embeddedItems[code] || "/mdh/items/" + code + ".png";
  }
  global.itemSource = itemSource;
  function itemIcon(item) {
    const src = itemSource(item.code);
    if (src) {
      const img = el("img", "itemArt");
      img.alt = "";
      img.onerror = () => img.replaceWith(el("i", "relic kit"));
      img.src = src;
      return img;
    }
    return el("i", item.permanent || item.name==="光环样品" ? "relic ring" : "relic kit");
  }
  global.previewTime = formatCountdown;
  global.unitSprite = resolveSprite;
  global.itemIcon = itemIcon;
  global.humanCard = renderHumanCard;
  global.renderMDH = renderMDH;
})(typeof window !== "undefined" ? window : globalThis);
