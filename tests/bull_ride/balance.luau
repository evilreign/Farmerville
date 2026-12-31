-- What the bull gives a minute against the race of the same tier (docs/LEVELS.md, "Pace, by the minute"):
-- a made-up player gets the same share of bucks and of rows right, with Auto on.
--   lune run tests/bull_ride/balance.luau [tier]
-- Prints: share right: bull / race (the same without the hot streak). Fails if a good player, 9 in 10 right,
-- doesn't get about the same from both, or if riding without a streak pays nearly as much as racing.
local fs=require("@lune/fs") local luau=require("@lune/luau") local process=require("@lune/process")
local TIERS=if process.args[1] then { tonumber(process.args[1]) } else { 1, 5, 9, 14, 18, 22, 27, 31, 36 }
local TIER, N = 1, 60
local failed = 0
local R={new=function(seed) local x=seed%2147483646+1 local function n() x=x*48271%2147483647 return x/2147483647 end n() return {NextNumber=function(_,a,b) return (a or 0)+n()*((b or 1)-(a or 0)) end,NextInteger=function(_,a,b) return a+math.floor(n()*(b-a+1)) end} end}
local function node(p) return setmetatable({path=p},{__index=function(_,k) if k=="Parent" then return node((p:match("^(.*)/[^/]+$"))) end return node(p.."/"..k) end}) end
local cache={}
local roblox=require("@lune/roblox")
local function load(p,sub) local key=p..(sub and "x" or "") if cache[key]==nil then local s=fs.readFile(p..".luau") if sub then s=s:gsub("BullRide.MOST = 0.5","BullRide.MOST = 0") end
 cache[key]=luau.load(luau.compile(s,{optimizationLevel=2}),{environment={Random=R,script=node(p),require=function(n) return load(n.path) end,Vector3=roblox.Vector3,CFrame=roblox.CFrame,Vector2=roblox.Vector2,Color3=roblox.Color3,Enum=roblox.Enum}}) () end return cache[key] end
local T="src/shared/Training/"
local new,old,Race=load(T.."BullRide"),load(T.."BullRide",true),load(T.."RoosterRace")
local U=load("src/shared/Config/Upgrades").BY_ID
local function bull(B,p,spread)
 local share,ticks=0,0 local prev math.randomseed(5)
 for seed=1,N do local sim=if prev then B.carryOn(prev,seed,TIER) else B.new(seed,TIER,true) local at,plan
  while not sim.done do local b=sim.bucks[sim.at] local i if b and at~=sim.at then at=sim.at plan=if math.random()<p then math.random(-spread,spread) else nil end
   if b and plan and sim:left(b)<=1-plan then i=b.press end sim:step(i) end share+=sim.share ticks+=sim.tick prev=sim end
 return share/ticks*1800,ticks/N/30,share/N end
local function race(p)
 local share,ticks=0,0 local prev math.randomseed(5)
 for seed=1,N do local sim=if prev then Race.carryOn(prev,seed,TIER) else Race.new(seed,TIER)
  local rows,order={},{} for _,o in sim.obstacles do if o.row>0 then if not rows[o.row] then rows[o.row]={s=o.s,list={}} table.insert(order,rows[o.row]) end table.insert(rows[o.row].list,o) end end
  local k,seen,ok,jumpAt,want=1,0,true,0,2
  while not sim.done do while order[k] and order[k].s<=sim.s do k+=1 end local r=order[k] local act
   if r then local first=r.list[1]
    local eta=math.floor((r.s-sim.s)/sim.v*30)
    if seen~=k then seen=k ok=math.random()<p jumpAt=math.random(1,7) end
    if ok then
     local jump,target=false,sim.lane
     if first.kind=="roller" or first.kind=="bull" or first.kind=="tornado" then local best=-1 for lane=1,3 do local l=Race.laneOf(first,sim.tier,sim.tick+eta,lane) local d=math.abs(lane-l)-0.1*math.abs(lane-sim.lanePos) if d>best then best=d target=lane end end
     else local by={} for _,o in r.list do by[o.lane]=o.kind end
      if by[1]=="hurdle" and by[2]=="hurdle" and by[3]=="hurdle" then jump=true
      else local pick for lane=1,3 do if by[lane]=="corn" then pick=lane end end
       for lane=1,3 do if not pick and by[lane]==nil then pick=lane end end
       for lane=1,3 do if not pick and by[lane]=="hurdle" then pick=lane jump=true end end target=pick end end
     if target~=sim.lane then act=if target>sim.lane then 1 else 2
     elseif jump and eta<=jumpAt+1 and sim.jump==0 then act=3 end
    end end
   sim:step(act) end share+=sim.share ticks+=sim.tick prev=sim end
 return share/ticks*1800,ticks/N/30,share/N end

for _, t in TIERS do
	TIER = t
	local bullXp, raceXp = U.bull.tiers[t].value, U.race.tiers[t].value
	local line = {}
	for _, p in { 0.7, 0.85, 0.9, 0.95, 1 } do
		local raced = race(p) * raceXp
		local now, plain = bull(new, p, 3) * bullXp / raced, bull(old, p, 3) * bullXp / raced
		table.insert(line, string.format("%d%%: %.2f (%.2f)", p * 100, now, plain))
		if (p == 0.9 and math.abs(now - 1) > 0.15) or plain >= 0.8 then
			failed += 1
		end
	end
	print(`tier {t}  ` .. table.concat(line, "   "))
end
print(if failed == 0 then "All good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
