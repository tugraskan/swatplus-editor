<script setup lang="ts">
	import { useRoute } from 'vue-router';
	const route = useRoute();
</script>

<template>
	<project-container>
		<div v-if="route.name == 'WaterAllocation'">
			<file-header input-file="place_of_use.wro" docs-path="water-allocation" use-io>
				Water Allocation
			</file-header>

			<v-alert type="info" icon="$info" variant="tonal" border="start" class="mb-4">
				Place your prepared place_of_use.wro and point_of_diver.wro files in the input files folder.
				In Run → Input Files, choose “provide my own” for both files under water_rights.
				The table below shows earlier project settings for reference.
			</v-alert>

			<grid-view 
				api-url="water_rights/allocation"
				hide-create use-dynamic-headers></grid-view>
		</div>
		<router-view></router-view>
	</project-container>
</template>
