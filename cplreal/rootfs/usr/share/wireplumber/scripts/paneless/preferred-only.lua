-- Sounds and Multimedia > Audio > "Use only preferred devices" (setting paneless.preferred-only, off as delivered).
-- On: a program that asks for a device of its own, or was moved to one, gets the preferred device all the same.  The device it asked for is
-- only left out here: with the setting off again it is back there.  Level meters and recordings of what is being played keep theirs.

lutils = require ("linking-utils")
log = Log.open_topic ("s-linking")

local STREAMS = { ["Stream/Output/Audio"] = true, ["Stream/Input/Audio"] = true }

SimpleEventHook {
  name = "linking/paneless-preferred-only",
  after = "linking/find-defined-target",
  before = { "linking/find-audio-group-target", "linking/find-filter-target", "linking/find-default-target", "linking/prepare-link" },
  interests = {
    EventInterest {
      Constraint { "event.type", "=", "select-target" },
    },
  },
  execute = function (event)
    if not Settings.get_boolean ("paneless.preferred-only") then
      return
    end
    local source, om, si, props, flags, target = lutils:unwrap_select_target_event (event)
    if not target or not STREAMS [props ["media.class"]] or props ["stream.monitor"] == "true"
        or props ["stream.capture.sink"] == "true" or props ["node.link-group"] then
      return
    end
    local wanted = lutils.findDefaultLinkable (si)
    if wanted and wanted.id ~= target.id and lutils.canLink (props, wanted) then
      local fits, through = lutils.checkPassthroughCompatibility (si, wanted)
      if fits then
        log:info (si, "... the preferred device instead: " .. tostring (wanted.properties ["node.name"]))
        flags.has_node_defined_target = false
        flags.has_defined_target = false
        flags.can_passthrough = through
        event:set_data ("target", wanted)
      end
    end
  end
}:register ()

Settings.subscribe ("paneless.preferred-only", function ()
  local source = Plugin.find ("standard-event-source")
  if source then
    source:call ("schedule-rescan", "linking")
  end
end)
