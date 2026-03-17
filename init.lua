-- Snow Yeti Mod for Luanti
-- Standalone entity (no mobs_redo dependency)
-- Uses time-based animation ranges for glTF model

-- Animation ranges in seconds (matching generate_yeti.py timeline at 15 FPS)
local ANIMS = {
    stand = {x = 0.067, y = 2.667, loop = true},
    walk  = {x = 2.733, y = 5.333, loop = true},
    punch = {x = 5.400, y = 7.333, loop = false},
    die   = {x = 7.400, y = 10.000, loop = false},
}

local function set_anim(self, name)
    if self._current_anim == name then
        return
    end
    self._current_anim = name
    local a = ANIMS[name]
    self.object:set_animation(
        {x = a.x, y = a.y},
        1,    -- speed multiplier
        0.3,  -- blend time (seconds) for smooth transitions
        a.loop
    )
end

-- Find nearest player within range
local function find_target(pos, range)
    local nearest = nil
    local nearest_dist = range + 1
    for _, player in ipairs(core.get_connected_players()) do
        local ppos = player:get_pos()
        local dist = vector.distance(pos, ppos)
        if dist < nearest_dist then
            nearest = player
            nearest_dist = dist
        end
    end
    if nearest_dist <= range then
        return nearest, nearest_dist
    end
    return nil, nil
end

core.register_entity("yeti:yeti", {
    initial_properties = {
        visual = "mesh",
        mesh = "yeti_yeti.glb",
        visual_size = {x = 12, y = 12},
        textures = {"yeti_yeti_mesh.png"},
        collisionbox = {-0.84, -0.01, -0.84, 0.84, 2.76, 0.84},
        hp_max = 35,
        physical = true,
        makes_footstep_sound = true,
        stepheight = 1.5,
    },

    _current_anim = nil,
    _state = "stand",
    _state_timer = 0,
    _attack_timer = 0,
    _target = nil,
    _walk_dir = nil,
    _death_timer = nil,
    _chase_dir = nil,
    _chase_retarget = 0,
    _hp = 35,
    _sound_timer = 0,

    on_activate = function(self, staticdata)
        if staticdata and staticdata ~= "" then
            local data = core.deserialize(staticdata)
            if data then
                self._hp = data.hp or 35
                self._state = data.state or "stand"
            end
        end
        self.object:set_armor_groups({fleshy = 80})
        self.object:set_acceleration({x = 0, y = -9.81, z = 0})
        set_anim(self, "stand")
        self._state = "stand"
        self._state_timer = math.random() * 3 + 3
    end,

    get_staticdata = function(self)
        return core.serialize({
            hp = self._hp,
            state = self._state,
        })
    end,

    on_step = function(self, dtime)
        local pos = self.object:get_pos()
        if not pos then return end

        -- Dead entity cleanup
        if self._death_timer then
            self._death_timer = self._death_timer - dtime
            if self._death_timer <= 0 then
                self.object:remove()
            end
            return
        end

        -- Random ambient sound
        self._sound_timer = self._sound_timer - dtime
        if self._sound_timer <= 0 then
            core.sound_play("yeti_random", {pos = pos, max_hear_distance = 16, gain = 0.8})
            self._sound_timer = math.random(8, 20)
        end

        -- Check for nearby player
        local target, target_dist = find_target(pos, 14)

        -- AI state machine
        if self._state == "stand" then
            set_anim(self, "stand")
            self.object:set_velocity({x = 0, y = self.object:get_velocity().y, z = 0})

            if target then
                self._target = target
                self._state = "chase"
                self._state_timer = 0
                return
            end

            self._state_timer = self._state_timer - dtime
            if self._state_timer <= 0 then
                -- Switch to wander
                self._state = "walk"
                local angle = math.random() * math.pi * 2
                self._walk_dir = {x = math.cos(angle), z = math.sin(angle)}
                self._state_timer = math.random() * 5 + 3
            end

        elseif self._state == "walk" then
            set_anim(self, "walk")

            if target then
                self._target = target
                self._state = "chase"
                self._state_timer = 0
                return
            end

            -- Walk in random direction
            local vel = self.object:get_velocity()
            local speed = 1.5
            self.object:set_velocity({
                x = self._walk_dir.x * speed,
                y = vel.y,
                z = self._walk_dir.z * speed,
            })
            -- Face movement direction
            local yaw = math.atan2(-self._walk_dir.x, self._walk_dir.z)
            self.object:set_yaw(yaw)

            -- Jump if hitting a wall
            local front = vector.add(pos, {
                x = self._walk_dir.x * 0.8,
                y = 0.5,
                z = self._walk_dir.z * 0.8,
            })
            local node = core.get_node(front)
            if core.registered_nodes[node.name] and core.registered_nodes[node.name].walkable then
                if vel.y == 0 then
                    self.object:set_velocity({
                        x = self._walk_dir.x * speed,
                        y = 6,
                        z = self._walk_dir.z * speed,
                    })
                end
            end

            self._state_timer = self._state_timer - dtime
            if self._state_timer <= 0 then
                self._state = "stand"
                self._state_timer = math.random() * 3 + 3
            end

        elseif self._state == "chase" then
            set_anim(self, "walk")

            -- Validate target
            if not self._target or not self._target:is_player()
                    or not self._target:get_pos()
                    or self._target:get_hp() <= 0 then
                self._target = nil
                self._state = "stand"
                self._state_timer = math.random() * 3 + 3
                return
            end

            local tpos = self._target:get_pos()
            local dist = vector.distance(pos, tpos)

            if dist > 16 then
                -- Lost target
                self._target = nil
                self._state = "stand"
                self._state_timer = math.random() * 3 + 3
                return
            end

            if dist <= 2.5 then
                -- In attack range
                self._state = "attack"
                self._attack_timer = 0.45  -- wind-up before damage
                set_anim(self, "punch")
                core.sound_play("yeti_attack", {pos = pos, max_hear_distance = 16, gain = 1.0})
                return
            end

            -- Only recalculate chase direction periodically
            self._chase_retarget = self._chase_retarget - dtime
            if self._chase_retarget <= 0 or not self._chase_dir then
                local dir = vector.direction(pos, tpos)
                -- Add some angular inaccuracy (yeti is a lumbering beast)
                local slop = (math.random() - 0.5) * 0.4
                local cos_s = math.cos(slop)
                local sin_s = math.sin(slop)
                self._chase_dir = {
                    x = dir.x * cos_s - dir.z * sin_s,
                    z = dir.x * sin_s + dir.z * cos_s,
                }
                self._chase_retarget = 0.6 + math.random() * 0.4
            end

            local speed = 4
            local vel = self.object:get_velocity()
            self.object:set_velocity({
                x = self._chase_dir.x * speed,
                y = vel.y,
                z = self._chase_dir.z * speed,
            })
            local yaw = math.atan2(-self._chase_dir.x, self._chase_dir.z)
            self.object:set_yaw(yaw)

            -- Jump if hitting a wall
            local front = vector.add(pos, {
                x = self._chase_dir.x * 0.8,
                y = 0.5,
                z = self._chase_dir.z * 0.8,
            })
            local node = core.get_node(front)
            if core.registered_nodes[node.name] and core.registered_nodes[node.name].walkable then
                if vel.y == 0 then
                    self.object:set_velocity({
                        x = self._chase_dir.x * speed,
                        y = 6,
                        z = self._chase_dir.z * speed,
                    })
                end
            end

        elseif self._state == "attack" then
            -- Stop moving during attack
            local vel = self.object:get_velocity()
            self.object:set_velocity({x = 0, y = vel.y, z = 0})

            self._attack_timer = self._attack_timer - dtime
            if self._attack_timer <= 0 then
                -- Deal damage
                if self._target and self._target:is_player()
                        and self._target:get_pos() then
                    local tpos = self._target:get_pos()
                    local dist = vector.distance(pos, tpos)
                    if dist <= 3.0 then
                        self._target:punch(self.object, 1.0,
                            {full_punch_interval = 1.0, damage_groups = {fleshy = 6}},
                            vector.direction(pos, tpos)
                        )
                    end
                end
                -- Pause before next action (let the punch animation finish)
                self._state = "attack_cooldown"
                self._attack_timer = 1.0 + math.random() * 0.5
                set_anim(self, "stand")
            end

        elseif self._state == "attack_cooldown" then
            -- Brief pause after attacking — heavy recovery
            local vel = self.object:get_velocity()
            self.object:set_velocity({x = 0, y = vel.y, z = 0})

            self._attack_timer = self._attack_timer - dtime
            if self._attack_timer <= 0 then
                self._chase_dir = nil
                self._chase_retarget = 0
                self._state = "chase"
            end
        end
    end,

    on_punch = function(self, puncher, time_from_last_punch, tool_capabilities, dir)
        if self._death_timer then
            return true  -- Already dying
        end

        -- Calculate damage from tool capabilities
        local damage = 1
        if tool_capabilities and tool_capabilities.damage_groups then
            damage = tool_capabilities.damage_groups.fleshy or 1
            -- Apply armor reduction
            local armor = 80
            damage = math.max(1, math.floor(damage * (armor / 100)))
        end

        self._hp = self._hp - damage

        -- Knockback
        if dir then
            local vel = self.object:get_velocity()
            self.object:set_velocity({
                x = dir.x * 5,
                y = (vel and vel.y or 0) + 3,
                z = dir.z * 5,
            })
        end

        -- Sound
        local pos = self.object:get_pos()
        if pos then
            core.sound_play("yeti_damage", {pos = pos, max_hear_distance = 16, gain = 1.0})
        end

        -- Aggro toward puncher
        if puncher and puncher:is_player() then
            self._target = puncher
            if self._state ~= "attack" then
                self._state = "chase"
            end
        end

        -- Death check
        if self._hp <= 0 then
            self:do_death()
        end

        return true  -- Cancel engine damage handling, we do it ourselves
    end,

    do_death = function(self)
        self._state = "die"
        set_anim(self, "die")

        local pos = self.object:get_pos()
        if not pos then return end

        core.sound_play("yeti_death", {pos = pos, max_hear_distance = 16, gain = 1.0})

        -- Stop movement
        local vel = self.object:get_velocity()
        self.object:set_velocity({x = 0, y = vel and vel.y or 0, z = 0})

        -- Drop coal lumps (always)
        local coal_count = math.random(1, 20)
        for i = 1, coal_count do
            local drop_pos = {
                x = pos.x + math.random() * 0.6 - 0.3,
                y = pos.y + 0.5,
                z = pos.z + math.random() * 0.6 - 0.3,
            }
            core.add_item(drop_pos, "default:coal_lump")
        end

        -- 1/3 chance for a worn stone tool
        if math.random(3) == 1 then
            local tools = {
                "default:pick_stone",
                "default:axe_stone",
                "default:sword_stone",
                "default:shovel_stone",
            }
            local tool = ItemStack(tools[math.random(#tools)])
            -- 30-80% worn (wear 19661-52428 out of 65535)
            tool:set_wear(math.random(19661, 52428))
            core.add_item(pos, tool)
        end

        -- Remove after death animation plays (~2.6s)
        self._death_timer = 2.6
    end,

    on_death = function(self, killer)
        -- Fallback if engine kills entity directly
        if not self._death_timer then
            self:do_death()
        end
    end,
})

-- Spawning via ABM on snow/ice nodes
core.register_abm({
    label = "Yeti spawning",
    nodenames = {"default:dirt_with_snow", "default:snowblock", "default:ice"},
    interval = 60,
    chance = 15000,
    catch_up = false,
    action = function(pos, node)
        -- Check light level (spawn in dark/dim areas)
        local above = {x = pos.x, y = pos.y + 1, z = pos.z}
        local light = core.get_node_light(above)
        if not light or light > 10 then
            return
        end

        -- Check space above (need 3 blocks of air)
        for y = 1, 3 do
            local check = {x = pos.x, y = pos.y + y, z = pos.z}
            local n = core.get_node(check)
            if n.name ~= "air" then
                return
            end
        end

        -- Limit active yetis in area
        local objs = core.get_objects_inside_radius(pos, 32)
        local yeti_count = 0
        for _, obj in ipairs(objs) do
            local ent = obj:get_luaentity()
            if ent and ent.name == "yeti:yeti" then
                yeti_count = yeti_count + 1
            end
        end
        if yeti_count >= 2 then
            return
        end

        -- Spawn
        local spawn_pos = {x = pos.x, y = pos.y + 1, z = pos.z}
        core.add_entity(spawn_pos, "yeti:yeti")
    end,
})

-- Spawn Egg
core.register_craftitem("yeti:egg", {
    description = "Snow Yeti Spawn Egg",
    inventory_image = "yeti_egg.png",
    on_place = function(itemstack, placer, pointed_thing)
        if pointed_thing.type == "node" then
            local pos = pointed_thing.above
            core.add_entity(pos, "yeti:yeti")
            if not core.is_creative_enabled(placer:get_player_name()) then
                itemstack:take_item()
            end
        end
        return itemstack
    end,
})
