S=${WORK:?作業場所}; q=$1; cd $S/game
XDG_DATA_HOME=$S/xdg$q XDG_CONFIG_HOME=$S/xdg$q XDG_CACHE_HOME=$S/xdg$q $S/godot/Godot_v4.7.2-stable_linux.x86_64 --headless --path . -s res://compat/mot.gd -- $2 $S/bal/fit.json $3 $4 $5 > $2.log 2>&1; grep -h "^DONE\|SCRIPT" $2.log | sort | uniq -c | head -4
