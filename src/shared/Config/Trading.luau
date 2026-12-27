--!strict
-- Trading between two players (docs/TRADING.md): the numbers, and what an offer looks like.
-- Used by server/Services/TradeService.luau and client/UI/TradeUI.luau.
--
--   Trading.count(offer)          -> how many different things are in it
--   Trading.sealed(count, open)   -> how many bags of feed of a kind can be traded

local Trading = {}

Trading.ATTRIBUTE = "Trading" -- of a Player, while they are in a trade
Trading.ASK_SECONDS = 30 -- how long a question stands
Trading.ASK_AGAIN = 45 -- after a no, before the same player can ask them again
Trading.LOOK_SECONDS = 3 -- nobody can accept this soon after an offer changed
Trading.MAX_KINDS = 12 -- different things on each side: every animal is one, and so is a pile

Trading.MAX_COINS = 1e15 -- in one offer; far under where a number stops counting in ones

-- Coins are a kind with one thing in it, Trading.COINS. Tickets, upgrades and buckets can't be traded.
export type Kind = "animal" | "good" | "item" | "coins"
Trading.COINS = "coins"
Trading.KINDS = { animal = "animals", good = "goods", item = "items" } :: { [string]: string }

-- In a trade that is going on: animals by uid.
export type Offer = {
	animals: { [string]: boolean },
	goods: { [string]: number }, -- by key (Config/Goods.luau)
	items: { [string]: number }, -- by id (Config/Catalog.luau)
	coins: number,
}

-- What the screens get. The animals are whole records, without where they stand.
export type Shown = { animals: { any }, goods: { [string]: number }, items: { [string]: number }, coins: number }

export type View = {
	version: number, -- goes up with every change to either offer; accepting names it
	partner: { userId: number, name: string, displayName: string },
	mine: Shown,
	theirs: Shown,
	accepted: boolean, -- by this player
	theyAccepted: boolean,
	acceptFrom: number, -- workspace:GetServerTimeNow() from which accepting works
	saving: boolean, -- both accepted; it can't be stopped any more
}

function Trading.newOffer(): Offer
	return { animals = {}, goods = {}, items = {}, coins = 0 }
end

function Trading.count(offer: any): number
	local n = if offer.coins > 0 then 1 else 0
	for _, list in { offer.animals, offer.goods, offer.items } do
		for _ in list do
			n += 1
		end
	end
	return n
end

-- The bag that was torn open stays with its owner.
function Trading.sealed(count: number, open: boolean): number
	return if open then count - 1 else count
end

return Trading
