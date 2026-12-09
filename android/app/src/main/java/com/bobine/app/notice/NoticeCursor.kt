package com.bobine.app.notice

class NoticeCursor(private val since: Long) {
    private var after = 0L

    fun path(): String = "/api/notifications?after=$after&since=$since"

    fun shows(lastId: Long, itemIds: List<Long>): Boolean {
        if (lastId < after) {
            after = 0
            return false
        }
        after = itemIds.lastOrNull() ?: lastId
        return true
    }
}
