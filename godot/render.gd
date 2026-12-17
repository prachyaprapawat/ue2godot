extends SceneTree
## godot --path <project> --script res://render.gd -- <job.json>
## Renders every listed .glb without light from the same cameras Unreal used. Needs a window (GPU).

var vp: SubViewport
var cam: Camera3D


func _initialize() -> void:
	run()


func run() -> void:
	var args := OS.get_cmdline_user_args()
	var job: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_MINIMIZED)  # stay out of the way
	vp = SubViewport.new()
	vp.size = Vector2i(int(job.tile), int(job.tile))
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	vp.debug_draw = Viewport.DEBUG_DRAW_UNSHADED
	root.add_child(vp)
	cam = Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	vp.add_child(cam)
	cam.current = true
	var done := 0
	for item in job.items:
		var it: Dictionary = item
		if await render_one(it, job.views, float(job.margin)):
			done += 1
	print("ue2godot: rendered %d of %d" % [done, job.items.size()])
	quit(0 if done == job.items.size() else 1)


func render_one(it: Dictionary, views: Array, margin: float) -> bool:
	var scene := load(it.res) as PackedScene
	if scene == null:
		printerr("ue2godot: cannot load ", it.res)
		return false
	var node := scene.instantiate()
	vp.add_child(node)
	var centre := Vector3(it.centre[0], it.centre[1], it.centre[2])
	var radius := float(it.radius)
	cam.size = 2.0 * radius * margin
	cam.near = 0.01 * radius
	cam.far = 8.0 * radius
	DirAccess.make_dir_recursive_absolute(String(it.out).get_base_dir())
	var ok := true
	for i in views.size():
		var dir := Vector3(views[i].dir[0], views[i].dir[1], views[i].dir[2]).normalized()
		var up := Vector3(views[i].up[0], views[i].up[1], views[i].up[2])
		cam.look_at_from_position(centre + dir * 4.0 * radius, centre, up)
		for k in 2:
			await process_frame
		RenderingServer.force_draw()      # also works when the window is minimised or covered
		var file := "%s__%d.png" % [it.out, i]
		if vp.get_texture().get_image().save_png(file) != OK:
			printerr("ue2godot: cannot write ", file)
			ok = false
	node.free()
	return ok
