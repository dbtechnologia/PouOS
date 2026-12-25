--
-- pouOS — marque et logo du chargeur (loader_brand="pouos", loader_logo="pouos").
--
return {
	brand = {
		ascii = {
			image = {
			    "                      ___  ____     _   ___  ",
			    "  _ __   ___  _   _  / _ \\/ ___|   / | / _ \\ ",
			    " | '_ \\ / _ \\| | | || | | \\___ \\   | || | | |",
			    " | |_) | (_) | |_| || |_| |___) |  | || |_| |",
			    " | .__/ \\___/ \\__,_| \\___/|____/   |_(_)___/ ",
			    " |_|                                          ",
			},
			requires_color = false,
		},
		fb = {
			image = "/boot/images/pouos-marque.png",
			width = 40,
		},
	},
	logo = {
		ascii = {
			image = {
			    "      \\   /      ",
			    "       .-.       ",
			    "      (   )      ",
			    "  \\  .-'-'-.  /  ",
			    "   -|  ---  |-   ",
			    "  / |  ---  | \\  ",
			    "    |  ---  |    ",
			    "  /  '-...-'  \\  ",
			},
			requires_color = false,
			shift = { x = 2, y = 4 },
		},
		fb = {
			image = "/boot/images/pouos-logo.png",
			width = 18,
		},
	},
}
