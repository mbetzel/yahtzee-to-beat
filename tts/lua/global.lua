-- Dieabolical TTS Global script. build.py prepends: RULES_VERSION, SPEC (from spec/game.yaml), LAYOUT (guids, seats).
-- Scripted: setup/deal, shop refresh, dice roll/return/gain, round counter, score helper (base rules).
-- Manual: bidding on the Action board, chips, Cash in points, seat picking, joker effects, writing scores.

local TOTAL_ROUNDS = SPEC.rounds
local state = {round = 0, started = false, variant = "standard", owned = {}}

local PB = {w = 1465, h = 914}            -- player-board.png px
local function dieSlotPx(i) return 142 + 140 * (i - 1), 271 end
local function reservePx(j) return 142 + 154 * (j - 1), 543 end

local NAMES = {
  three_kind = "3 of a Kind", four_kind = "4 of a Kind", six_kind = "Six of a Kind", seven_kind = "Seven of a Kind",
}

local function say(msg, color)
  if color then printToColor(msg, color, {0.9, 0.9, 0.5}) else broadcastToAll(msg, {0.9, 0.9, 0.5}) end
end

local function seatFor(color)
  for _, s in ipairs(LAYOUT.seats) do if s.color == color then return s end end
end

local function seatedSeats()
  local out = {}
  for _, c in ipairs(getSeatedPlayers()) do
    local s = seatFor(c)
    if s then out[#out + 1] = s end
  end
  return out
end

-- ---------- geometry ----------
-- World point of player-board image fraction (fx, fy), from the board's position and yaw
-- (world sizes come from build.py; the art is upright for its owner at rotY - art_yaw).
local function boardPoint(s, fx, fy, lift)
  local b = getObjectFromGUID(s.board)
  local p, t = b.getPosition(), math.rad(b.getRotation().y - LAYOUT.art_yaw)
  local lx, lz = (fx - 0.5) * LAYOUT.board.w, (0.5 - fy) * LAYOUT.board.h
  return {x = p.x + lx * math.cos(t) + lz * math.sin(t), y = p.y + lift,
          z = p.z - lx * math.sin(t) + lz * math.cos(t)}
end

local function frames(n)
  for _ = 1, n do coroutine.yield(0) end
end

-- ---------- state ----------
function onSave() return JSON.encode(state) end

local function ownedOf(color)
  return state.owned[color] or SPEC.setup.dice
end

-- menu panels: one per seat colour + "Other" (build.py); Hide/Show is per player
local function menuId(color)
  return seatFor(color) and color or "Other"
end

local function updateRoundText()
  local t = "Not started"
  if state.started then
    if state.round > TOTAL_ROUNDS then t = "Game over"
    else t = "Round " .. state.round .. "/" .. TOTAL_ROUNDS .. " " .. state.variant:gsub("_", "-") end
  end
  for _, id in ipairs(LAYOUT.menu.ids) do UI.setValue("roundText_" .. id, t) end
end

local menuHidden = {}
function ui_toggle_menu(player)
  local id = menuId(player.color)
  menuHidden[id] = not menuHidden[id]
  UI.setAttribute("menuBody_" .. id, "active", menuHidden[id] and "false" or "true")
  UI.setAttribute("menu_" .. id, "height", menuHidden[id] and LAYOUT.menu.h_min or LAYOUT.menu.h)
end

function onLoad(saved)
  if saved and saved ~= "" then
    local ok, s = pcall(JSON.decode, saved)
    if ok and type(s) == "table" then state = s; state.owned = state.owned or {} end
  end
  Wait.time(updateRoundText, 1)
  print("Dieabolical - rules v" .. RULES_VERSION .. ". Sit in Red, Blue, Green or Yellow. Use the menu on the right edge (drag its title, Hide/Show collapses it); 'Help' for the order.")
end

function onPlayerChangeColor(color)
  local s = seatFor(color)
  if not s then return end
  local p = Player[color]
  if p and p.seated then
    p.lookAt({position = {s.cam.x, 0, s.cam.z}, pitch = 55, yaw = s.cam.yaw, distance = 26})
  end
end

-- ---------- card zones ----------
local function zoneObjects(guid, kinds)
  local z = getObjectFromGUID(guid)
  local out = {}
  if not z then return out end
  for _, o in ipairs(z.getObjects()) do
    if kinds[o.type] then out[#out + 1] = o end
  end
  return out
end
local CARDS = {Card = true, Deck = true}

local function findDraw()
  local l = zoneObjects(LAYOUT.zone_deck, CARDS)
  return l[1]
end
local function findDiscard()
  local l = zoneObjects(LAYOUT.zone_discard, CARDS)
  return l[1]
end
local function shopCards()
  local l = zoneObjects(LAYOUT.zone_shop, {Card = true})
  table.sort(l, function(a, b) return a.getPosition().x < b.getPosition().x end)
  return l
end

local function rowSize()
  if state.variant == "jokers_only" then return math.min(6, math.max(1, #seatedSeats()) + 2) end
  return SPEC.shop.row
end

local function slotPos(i, n)
  local x = (i - (n + 1) / 2) * LAYOUT.shop_pitch
  return {x = x, y = 1.2, z = LAYOUT.shop_z}
end

-- Take the top card of the draw pile to pos, face up. Reshuffles discards if empty. Call inside a coroutine.
local function drawTo(pos)
  local d = findDraw()
  if d == nil then
    local disc = findDiscard()
    if disc == nil then return nil end
    say("Joker deck empty: shuffling the discards into a new deck.")
    disc.setRotation({0, 180, 180})
    disc.setPosition({x = LAYOUT.deck_pos.x, y = 2, z = LAYOUT.deck_pos.z})
    frames(60)
    d = findDraw()
    if d == nil then return nil end
    if d.type == "Deck" then d.shuffle() end
    frames(60)
    d = findDraw()
    if d == nil then return nil end
  end
  local card
  if d.type == "Deck" then
    card = d.takeObject({position = pos, rotation = {0, 180, 0}})
  else
    d.setRotation({0, 180, 0})
    d.setPositionSmooth(pos, false, true)
    card = d
  end
  frames(40)
  return card
end

-- ---------- setup ----------
local function setup(variant)
  if state.started then say("Game already started. Reload the save to reset.") return end
  local d = findDraw()
  if d == nil or d.type ~= "Deck" then say("Joker deck not found at the deck spot.") return end
  state.variant = variant
  state.owned = {}
  d.shuffle()
  local seats = seatedSeats()
  if #seats == 0 then say("Sit in Red, Blue, Green or Yellow first.") return end
  for _, s in ipairs(seats) do
    state.owned[s.color] = SPEC.setup.dice
    d.deal(SPEC.shop.start_deal, s.color)
  end
  for _, s in ipairs(LAYOUT.seats) do state.owned[s.color] = SPEC.setup.dice end
  for _, s in ipairs(LAYOUT.seats) do ui_return_dice_for(s) end
  say("Each player holds " .. SPEC.shop.start_deal .. " jokers in hand. KEEP ONE (put it face up to the right of your board: your joker area) " ..
      "and drop the other onto the joker deck. Then press 'Start'.")
  if variant == "standard" then
    say("Standard board: leave the 2 Long Arms cards (Jokers-only variant) alone.")
  end
end

function ui_setup_standard(player) setup("standard") end
function ui_setup_jokers_only(player) setup("jokers_only") end

-- ---------- dice ----------
function ui_return_dice_for(s)
  local n = ownedOf(s.color)
  for i, g in ipairs(s.dice) do
    local die = getObjectFromGUID(g)
    if die then
      local px, py
      if i <= n then px, py = dieSlotPx(i) else px, py = reservePx(i - n) end
      local p = boardPoint(s, px / PB.w, py / PB.h, 1.0)
      die.setPositionSmooth(p, false, true)
    end
  end
end

local function ownedDice(s)
  local out = {}
  for i = 1, ownedOf(s.color) do
    local die = getObjectFromGUID(s.dice[i])
    if die then out[#out + 1] = die end
  end
  return out
end

local function hasDeepPockets(s)
  local function scan(list)
    for _, o in ipairs(list) do
      if o.type == "Card" and o.getName():find("Deep Pockets", 1, true) and not o.is_face_down then return true end
    end
    return false
  end
  if scan(zoneObjects(s.jokers, {Card = true})) then return true end
  local p = Player[s.color]
  if p and p.seated and scan(p.getHandObjects()) then return true end
  return false
end

function ui_roll(player)
  local s = seatFor(player.color)
  if not s then return end
  local mine, sel = {}, {}
  for _, o in ipairs(ownedDice(s)) do mine[o.guid] = o end
  for _, o in ipairs(player.getSelectedObjects()) do
    if mine[o.guid] then sel[#sel + 1] = o end
  end
  local list = #sel > 0 and sel or ownedDice(s)
  for _, o in ipairs(list) do o.roll() end
end

function ui_return_mine(player)
  local s = seatFor(player.color)
  if s then ui_return_dice_for(s) end
end

function ui_gain_die(player)
  local s = seatFor(player.color)
  if not s then return end
  local cap = SPEC.limits.dice_max + (hasDeepPockets(s) and 1 or 0)
  local n = ownedOf(s.color)
  if n >= cap then say("You own your dice max (" .. cap .. ").", player.color) return end
  state.owned[s.color] = n + 1
  ui_return_dice_for(s)
  say(player.color .. " now owns " .. (n + 1) .. " dice (rolled from next round).")
end

function ui_lose_die(player)
  local s = seatFor(player.color)
  if not s then return end
  local n = ownedOf(s.color)
  if n <= SPEC.setup.dice then say("You are at the starting " .. SPEC.setup.dice .. " dice.", player.color) return end
  state.owned[s.color] = n - 1
  ui_return_dice_for(s)
  say(player.color .. " now owns " .. (n - 1) .. " dice (extra die back to reserve).")
end

-- ---------- shop ----------
local function placeRow(cards, n)
  for i, c in ipairs(cards) do c.setPositionSmooth(slotPos(i, n), false, true) end
end

local function refreshShop(rotate)
  local n = rowSize()
  local cards = shopCards()
  if rotate and #cards >= n and #cards > 0 then
    local oldest = table.remove(cards, 1)
    oldest.setPositionSmooth({x = LAYOUT.discard_pos.x, y = 2, z = LAYOUT.discard_pos.z}, false, true)
    say("Nobody took a card: the oldest joker is discarded.")
    frames(40)
  end
  placeRow(cards, n)
  frames(30)
  while #cards < n do
    local c = drawTo(slotPos(#cards + 1, n))
    if c == nil then say("Joker deck and discards are empty: shop row stays short.") break end
    cards[#cards + 1] = c
  end
  return true
end

function ui_refresh_shop(player)
  if not state.started then say("Press Start first.", player.color) return end
  startLuaCoroutine(Global, "co_refresh")
end
function co_refresh() refreshShop(true) return 1 end

-- ---------- start / rounds ----------
function co_start()
  local d = findDraw()
  if d and d.type == "Deck" then d.shuffle() end
  frames(30)
  if state.variant == "jokers_only" then
    local la = zoneObjects(LAYOUT.zone_longarms, CARDS)[1]
    local deck = findDraw()
    if la and deck then
      deck.putObject(la)
      frames(40)
      deck = findDraw()
      if deck and deck.type == "Deck" then deck.shuffle() end
      frames(30)
    end
  end
  state.started = true
  state.round = 1
  updateRoundText()
  refreshShop(false)
  say("Round 1. Roll with the menu button (or by hand), score one box, then bid on the Action board.")
  return 1
end

function ui_start(player)
  if state.started then say("Already started.", player.color) return end
  startLuaCoroutine(Global, "co_start")
end

function co_end_round()
  for _, s in ipairs(LAYOUT.seats) do ui_return_dice_for(s) end
  if state.round >= TOTAL_ROUNDS then
    say("Round " .. TOTAL_ROUNDS .. " done. Total your sheet: boxes + upper bonus (" .. SPEC.upper_bonus.points ..
        " at " .. SPEC.upper_bonus.threshold .. "+) + Cash in + Silver Lining. Highest wins.")
    state.round = TOTAL_ROUNDS + 1
    updateRoundText()
    return 1
  end
  frames(30)
  refreshShop(true)
  state.round = state.round + 1
  updateRoundText()
  say("Round " .. state.round .. ". Roll!")
  return 1
end

function ui_end_round(player)
  if not state.started then say("Press Start first.", player.color) return end
  if state.round > TOTAL_ROUNDS then say("The game is over.", player.color) return end
  startLuaCoroutine(Global, "co_end_round")
end

function ui_help(player)
  say("The menu panel can be dragged by its title and collapsed with Hide/Show. " ..
      "Order: 1a/1b deal starting jokers; keep one face up, drop the other on the joker deck; 2 Start. " ..
      "Each round: Roll (select dice and press Roll to reroll; Topsy and chips by hand), Score helper, " ..
      "commit dice, bid on the Action board, resolve spaces by hand, take bought cards to your joker area, " ..
      "then End round. Write scores on the score sheet with the pen (drawing tool).", player.color)
end

-- ---------- score helper (base rules: no joker effects) ----------
local function label(id)
  return NAMES[id] or (id:gsub("_", " "):gsub("(%a)(%w*)", function(a, b) return a:upper() .. b end))
end

local function sorted(list, desc)
  local t = {}
  for _, v in ipairs(list) do t[#t + 1] = v end
  table.sort(t, function(a, b) if desc then return a > b else return a < b end end)
  return t
end

local function copy(t)
  local o = {}
  for k, v in pairs(t) do o[k] = v end
  return o
end

local function sum(list)
  local t = 0
  for _, v in ipairs(list) do t = t + v end
  return t
end

-- remove `n` dice showing face f from pool (counts table) and return them
local function take(counts, f, n)
  counts[f] = counts[f] - n
  local out = {}
  for _ = 1, n do out[#out + 1] = f end
  return out
end

local function expand(counts)
  local out = {}
  for f = 6, 1, -1 do for _ = 1, counts[f] do out[#out + 1] = f end end
  return out
end

local function evalCategory(id, c, vals, counts)
  local lim = SPEC.limits.commit_max_sum
  local res = {}   -- {score, commit, action_extra, note}
  local x = c.x or 1
  if c.commit == "matching" then
    if counts[c.face] > 0 then
      local n = counts[c.face]
      local commit = {}
      for _ = 1, n do commit[#commit + 1] = c.face end
      return {score = n * c.face, commit = commit}
    end
    return nil
  end
  local pat = c.pattern
  if pat.kind then
    local sizes = pat.kind
    if #sizes == 1 then
      local k = sizes[1]
      local best
      for f = 6, 1, -1 do
        if counts[f] >= k then
          local cp = copy(counts)
          local commit
          if c.commit == "kickers" then
            commit = take(cp, f, k)
            local rest = expand(cp)
            local extra = {}
            for i = 1, math.min(lim - k, #rest) do extra[#extra + 1] = rest[i] end
            local base = sum(commit)
            local mx = base + sum(extra)
            local sc = {score = mx, base = base, commit = commit, kickers = extra}
            if not best or mx > best.score then best = sc end
          else
            commit = take(cp, f, counts[f])   -- all matching (5+/6+/7+ alike)
            local sc = {score = c.score, commit = commit}
            if not best then best = sc end
          end
        end
      end
      return best
    end
    -- multi-group: distinct faces per group, best total
    local best
    local function rec(i, used, commit, cp, pairFaces)
      if i > #sizes then
        local score
        if c.score == "high_pair" then
          local hi = 0
          for _, f in ipairs(pairFaces) do if f > hi then hi = f end end
          score = hi * 2 * x
        else score = c.score end
        local extra
        if c.to_action == "lower_pair" then
          local lo = 7
          for _, f in ipairs(pairFaces) do if f < lo then lo = f end end
          extra = {lo, lo}
        end
        if not best or score > best.score then best = {score = score, commit = commit, action_extra = extra} end
        return
      end
      for f = 6, 1, -1 do
        if not used[f] and cp[f] >= sizes[i] then
          local u2 = copy(used)
          u2[f] = true
          local cp2 = copy(cp)
          local got = take(cp2, f, sizes[i])
          local cm = copy(commit)
          for _, v in ipairs(got) do cm[#cm + 1] = v end
          local pf = copy(pairFaces)
          pf[#pf + 1] = f
          rec(i + 1, u2, cm, cp2, pf)
        end
      end
    end
    rec(1, {}, {}, copy(counts), {})
    return best
  elseif pat.run then
    local L = pat.run
    for s = 7 - L, 1, -1 do
      local ok = true
      for f = s, s + L - 1 do if counts[f] == 0 then ok = false end end
      if ok then
        local commit = {}
        for f = s, s + L - 1 do commit[#commit + 1] = f end
        return {score = c.score, commit = commit}
      end
    end
    return nil
  elseif pat.any then
    local desc = sorted(vals, true)
    local commit = {desc[1]}
    local extra = {}
    for i = 2, math.min(lim, #desc) do extra[#extra + 1] = desc[i] end
    return {score = sum(commit) + sum(extra), base = sum(commit), commit = commit, kickers = extra}
  elseif pat.count then
    local asc = sorted(vals, false)
    if #asc < pat.count then return nil end
    local commit = {}
    for i = 1, pat.count do commit[#commit + 1] = asc[i] end
    if sum(commit) <= pat.max_sum then
      return {score = c.score, commit = commit, action_extra = (c.to_action == "all") and commit or nil}
    end
  end
  return nil
end

local function fmt(list)
  local t = {}
  for _, v in ipairs(list) do t[#t + 1] = tostring(v) end
  return table.concat(t, "-")
end

function ui_score(player)
  local s = seatFor(player.color)
  if not s then return end
  local dice = {}
  local sel = player.getSelectedObjects()
  local mine = {}
  for _, o in ipairs(ownedDice(s)) do mine[o.guid] = true end
  for _, o in ipairs(sel) do if mine[o.guid] then dice[#dice + 1] = o end end
  if #dice == 0 then dice = ownedDice(s) end
  local vals = {}
  for _, d in ipairs(dice) do
    local v = d.getValue()
    if type(v) == "number" and v >= 1 and v <= 6 then vals[#vals + 1] = v end
  end
  if #vals == 0 then say("No rolled dice found.", player.color) return end
  local counts = {0, 0, 0, 0, 0, 0}
  for _, v in ipairs(vals) do counts[v] = counts[v] + 1 end
  say("Dice: " .. fmt(sorted(vals, true)) .. "  (base rules only; add joker effects yourself; Wild Ones, Topsy, chips not applied)", player.color)
  local total = sum(vals)
  local lines = {}
  for id, c in pairs(SPEC.categories) do
    local r = evalCategory(id, c, vals, counts)
    if r then
      local committed = sum(r.commit)
      local action = total - committed
      if r.kickers then action = action - sum(r.kickers) end
      if r.action_extra then action = action + sum(r.action_extra) end
      local line = label(id) .. (c.section == "joker" and " [joker box]" or "") .. ": " .. r.score ..
        "  commit " .. fmt(r.commit)
      if r.kickers and #r.kickers > 0 then
        line = line .. " + kickers " .. fmt(r.kickers) .. " (base " .. r.base .. " with none)"
      end
      line = line .. "  -> Action pips " .. action
      lines[#lines + 1] = {c.section == "upper" and 0 or (c.section == "lower" and 1 or 2), id, line}
    end
  end
  table.sort(lines, function(a, b) if a[1] ~= b[1] then return a[1] < b[1] end return a[2] < b[2] end)
  if #lines == 0 then say("No box can score with these dice (check your open boxes: scratch).", player.color) return end
  for _, l in ipairs(lines) do printToColor(l[3], player.color, {0.8, 0.9, 1}) end
end
